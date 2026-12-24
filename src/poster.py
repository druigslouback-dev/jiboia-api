import json
import os
import time
from typing import Optional
import requests


from google.oauth2 import service_account
from googleapiclient.discovery import build
from pydantic import BaseModel, Field, HttpUrl


class PublishPayload(BaseModel):
    ig_user_id: str = Field(min_length=3)
    image_url: HttpUrl
    caption: str = Field(max_length=2200)
    access_token: str = Field(min_length=10)


def get_drive_service(sa_json_str: str):
    info = json.loads(sa_json_str)
    scopes = ["https://www.googleapis.com/auth/drive"]
    creds = service_account.Credentials.from_service_account_info(info, scopes=scopes)
    return build("drive", "v3", credentials=creds)


def pick_oldest_image(service, queue_folder_id: str) -> Optional[dict]:
    query = (
        f"'{queue_folder_id}' in parents and trashed = false "
        "and (mimeType = 'image/jpeg' or mimeType = 'image/png')"
    )
    res = (
        service.files()
        .list(
            q=query,
            orderBy="createdTime asc",
            pageSize=1,
            fields="files(id, name, mimeType)",
        )
        .execute()
    )
    files = res.get("files", [])
    return files[0] if files else None


def build_caption(filename: str) -> str:
    base = os.path.splitext(filename)[0].replace("_", " ").strip()
    return f"{base}\n\n#detalhes #processo"


def publish_to_instagram(payload: PublishPayload) -> str:
    base_url = f"https://graph.facebook.com/v21.0/{payload.ig_user_id}"

    # 1. Criar container de mídia
    container_resp = requests.post(
        f"{base_url}/media",
        data={
            "image_url": str(payload.image_url),
            "caption": payload.caption,
            "access_token": payload.access_token,
        },
        timeout=30,
    )
    container_resp.raise_for_status()
    creation_id = container_resp.json()["id"]

    # Pausa curta para processamento da mídia pela Meta
    time.sleep(5)

    # 2. Publicar container
    publish_resp = requests.post(
        f"{base_url}/media_publish",
        data={
            "creation_id": creation_id,
            "access_token": payload.access_token,
        },
        timeout=30,
    )
    publish_resp.raise_for_status()
    return publish_resp.json()["id"]


def move_file(service, file_id: str, from_folder_id: str, to_folder_id: str):
    service.files().update(
        fileId=file_id,
        addParents=to_folder_id,
        removeParents=from_folder_id,
        fields="id, parents",
    ).execute()


def run_poster() -> dict:
    queue_id = os.environ["DRIVE_QUEUE_FOLDER_ID"]
    posted_id = os.environ["DRIVE_POSTED_FOLDER_ID"]
    sa_json = os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"]

    drive = get_drive_service(sa_json)
    target = pick_oldest_image(drive, queue_id)
    if not target:
        return {"status": "empty", "message": "Fila vazia. Nada para postar hoje."}

    file_id = target["id"]
    image_url = f"https://drive.google.com/uc?export=download&id={file_id}"

    payload = PublishPayload(
        ig_user_id=os.environ["IG_USER_ID"],
        image_url=HttpUrl(image_url),
        caption=build_caption(target["name"]),
        access_token=os.environ["IG_ACCESS_TOKEN"],
    )

    media_id = publish_to_instagram(payload)
    move_file(drive, file_id, queue_id, posted_id)
    return {
        "status": "published",
        "file": target["name"],
        "ig_media_id": media_id,
    }


def main():
    result = run_poster()
    print(result)


if __name__ == "__main__":
    main()
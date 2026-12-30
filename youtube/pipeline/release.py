"""承認の記録と YouTube への投稿。承認後に動画・サムネイル・説明文が変わると投稿できない。

  python release.py auth                         最初の 1 回だけ。ブラウザーで投稿先のチャンネルを許可する
  python release.py approve <エピソード> --by 名前   人が動画を見て OK を出したあとに実行する
  python release.py upload  <エピソード> [--privacy public|unlisted|private] [--at 2027-01-05T18:00:00+09:00]
"""
import argparse, datetime, hashlib, json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SECRETS = ROOT / "secrets"  # .gitignore 済み
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
load = lambda p: json.loads(p.read_text("utf-8"))
save = lambda p, d: p.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", "utf-8")


def metadata(ep_dir):
    ep, cfg = load(ep_dir / "episode.json"), load(ROOT / "config.json")
    if len(ep["title"]) > 100 or len(ep["description"].encode()) > 5000 or set("<>") & set(ep["title"] + ep["description"]):
        sys.exit("タイトルは100文字、説明は5000バイトまでで、< と > は使えません")
    if cfg["voice"]["credit"] not in ep["description"]:
        sys.exit(f"説明文に、音声のクレジット「{cfg['voice']['credit']}」がありません（表記は利用条件です）")
    return {
        "snippet": {"title": ep["title"], "description": ep["description"], "tags": ep["tags"], "categoryId": cfg["category_id"],
                    "defaultLanguage": cfg["language"], "defaultAudioLanguage": cfg["language"]},
        "status": {"selfDeclaredMadeForKids": cfg["made_for_kids"],
                   "containsSyntheticMedia": ep.get("contains_synthetic_media", cfg["contains_synthetic_media"])},
    }


def digest(ep_dir):
    h = hashlib.sha256(json.dumps(metadata(ep_dir), ensure_ascii=False, sort_keys=True).encode())
    for name in ("video.mp4", "thumbnail.png"):
        h.update(hashlib.sha256((ep_dir / "build" / name).read_bytes()).digest())
    return h.hexdigest()


def credentials(login=False):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    token = SECRETS / "token.json"
    if login:
        creds = InstalledAppFlow.from_client_secrets_file(str(SECRETS / "client_secret.json"), SCOPES).run_local_server(port=0)
    elif token.exists():
        creds = Credentials.from_authorized_user_file(str(token), SCOPES)
        if not creds.valid:
            creds.refresh(Request())
    else:
        sys.exit("先に python release.py auth を実行してください")
    token.write_text(creds.to_json(), "utf-8")
    return creds


def check(ep_dir):
    ok = ep_dir / "approval.json"
    if not ok.exists():
        sys.exit("まだ承認されていません")
    if load(ok)["sha256"] != digest(ep_dir):
        sys.exit("承認後に動画・サムネイル・説明文のどれかが変わっています。もう一度確認してください")
    if (ep_dir / "uploaded.json").exists():
        sys.exit(f"投稿済みです: {load(ep_dir / 'uploaded.json')['url']}")


def upload(ep_dir, privacy, at):
    check(ep_dir)
    body = metadata(ep_dir)
    body["status"]["privacyStatus"] = privacy
    if at:
        when = datetime.datetime.fromisoformat(at)
        if when.tzinfo is None or when <= datetime.datetime.now(datetime.timezone.utc):
            sys.exit("--at には、時差を付けた未来の日時を指定してください")
        # 予約投稿は「非公開で上げて、指定時刻に公開」という仕組み
        body["status"].update(privacyStatus="private", publishAt=when.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    yt = build("youtube", "v3", credentials=credentials())
    media = MediaFileUpload(str(ep_dir / "build" / "video.mp4"), mimetype="video/mp4", chunksize=8 << 20, resumable=True)
    req, res = yt.videos().insert(part="snippet,status", body=body, media_body=media), None
    while res is None:
        progress, res = req.next_chunk(num_retries=5)
        if progress:
            print(f"{progress.progress():.0%}", flush=True)
    url = f"https://youtu.be/{res['id']}"
    save(ep_dir / "uploaded.json", {"id": res["id"], "url": url, "requested": body["status"], "status": res["status"],
                                    "at": datetime.datetime.now().astimezone().isoformat(timespec="seconds")})
    print("投稿しました:", url, "公開設定:", res["status"]["privacyStatus"])
    try:
        yt.thumbnails().set(videoId=res["id"], media_body=str(ep_dir / "build" / "thumbnail.png")).execute()
    except Exception as e:  # 電話番号の確認が済んでいないチャンネルなどでは設定できない
        print("サムネイルは設定できませんでした。YouTube Studio で設定してください:", e)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = a.add_subparsers(dest="cmd", required=True)
    s.add_parser("auth")
    p = s.add_parser("approve"); p.add_argument("episode", type=pathlib.Path); p.add_argument("--by", required=True)
    p = s.add_parser("upload"); p.add_argument("episode", type=pathlib.Path)
    p.add_argument("--privacy", choices=["public", "unlisted", "private"], default="private"); p.add_argument("--at")
    a = a.parse_args()
    if a.cmd == "auth":
        credentials(login=True); print("認証できました")
    elif a.cmd == "approve":
        save(a.episode / "approval.json", {"by": a.by, "at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "sha256": digest(a.episode)})
        print("承認を記録しました")
    else:
        upload(a.episode, a.privacy, a.at)


if __name__ == "__main__":
    main()

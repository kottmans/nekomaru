from typing import Dict

from szurubooru import rest
from szurubooru.func import auth, file_uploads, sources


@rest.routes.post("/uploads/?")
def create_temporary_file(
    ctx: rest.Context, _params: Dict[str, str] = {}
) -> rest.Response:
    auth.verify_privilege(ctx.user, "uploads:create")
    content = ctx.get_file(
        "content",
        allow_tokens=False,
        use_video_downloader=auth.has_privilege(
            ctx.user, "uploads:use_downloader"
        ),
    )
    content_url = ctx.get_param_as_string("contentUrl", default="")
    provenance = file_uploads.provenance_for(
        ctx.fetch_chains.get("content"),
        sources.page_url_for(content_url) if content_url else None,
    )
    token = file_uploads.save(content, provenance)
    return {"token": token}

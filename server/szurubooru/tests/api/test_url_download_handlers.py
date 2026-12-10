"""Characterization of the URL-accepting handlers without other tests (T-006).

Post creation and editing already have tests for `contentUrl`. These pin how
the temporary-upload and reverse-search handlers hand a URL to the downloader,
which the redesign in NEKO-002 must keep.
"""

from unittest.mock import ANY, patch

import pytest

from szurubooru import api, errors, model


@pytest.fixture(autouse=True)
def inject_config(config_injector):
    config_injector(
        {
            "privileges": {
                "uploads:create": model.User.RANK_REGULAR,
                "uploads:use_downloader": model.User.RANK_POWER,
                "posts:reverse_search": model.User.RANK_REGULAR,
            },
        }
    )


@pytest.mark.parametrize(
    "rank,use_video_downloader",
    [
        (model.User.RANK_REGULAR, False),
        (model.User.RANK_POWER, True),
    ],
)
def test_temporary_upload_from_url_uses_yt_dlp_only_with_privilege(
    context_factory, user_factory, rank, use_video_downloader
):
    def download(url, use_video_downloader, chain):
        chain.append(url)
        return b"content"

    with patch(
        "szurubooru.func.net.download", side_effect=download
    ) as download_mock, patch(
        "szurubooru.func.file_uploads.save", return_value="token"
    ) as save:
        result = api.upload_api.create_temporary_file(
            context_factory(
                params={"contentUrl": "https://example.com/a.png"},
                user=user_factory(rank=rank),
            )
        )

    assert result == {"token": "token"}
    download_mock.assert_called_once_with(
        "https://example.com/a.png",
        use_video_downloader=use_video_downloader,
        chain=ANY,
    )
    content, provenance = save.call_args.args
    assert content == b"content"
    assert provenance.kind == "fetch"
    assert provenance.matches("https://example.com/a.png")


def test_temporary_upload_does_not_accept_a_token(
    context_factory, user_factory
):
    with patch("szurubooru.func.net.download") as download, patch(
        "szurubooru.func.file_uploads.get"
    ) as get:
        with pytest.raises(errors.MissingRequiredFileError):
            api.upload_api.create_temporary_file(
                context_factory(
                    params={"contentToken": "checksum"},
                    user=user_factory(rank=model.User.RANK_POWER),
                )
            )
    get.assert_not_called()
    download.assert_not_called()


def test_reverse_search_from_url_never_uses_yt_dlp(
    context_factory, user_factory
):
    with patch(
        "szurubooru.func.net.download", return_value=b"content"
    ) as download, patch(
        "szurubooru.func.posts.search_by_image", return_value=[]
    ), patch(
        "szurubooru.func.posts.search_by_image_exact", return_value=None
    ):
        result = api.post_api.get_posts_by_image(
            context_factory(
                params={"contentUrl": "https://example.com/a.png"},
                user=user_factory(rank=model.User.RANK_POWER),
            )
        )

    assert result == {"exactPost": None, "similarPosts": []}
    download.assert_called_once_with(
        "https://example.com/a.png", use_video_downloader=False, chain=ANY
    )

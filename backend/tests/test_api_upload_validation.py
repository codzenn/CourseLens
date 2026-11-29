import hashlib
from uuid import uuid4

import pytest

from app.api.errors import APIError
from app.api.schemas import UploadManifestItem
from app.api.services.uploads import validate_subtitle_upload

VALID_VTT = b"""WEBVTT

00:00:00.000 --> 00:00:01.000
Course transcript.
"""


def _manifest_item():
    return UploadManifestItem(
        section_id=uuid4(),
        title="Lesson",
        position=0,
    )


def test_upload_validation_preserves_safe_basename_and_content_hash():
    upload = validate_subtitle_upload(
        "../../module\\lesson.vtt",
        VALID_VTT,
        _manifest_item(),
    )

    assert upload.filename == "lesson.vtt"
    assert upload.source_format == "vtt"
    assert upload.content_sha256 == hashlib.sha256(VALID_VTT).hexdigest()


@pytest.mark.parametrize(
    ("filename", "content", "error_code"),
    [
        ("lesson.txt", VALID_VTT, "unsupported_subtitle_format"),
        ("lesson.vtt", b"\xff", "invalid_text_encoding"),
        ("lesson.vtt", b"WEBVTT\n\nnot a valid cue", "invalid_subtitle_content"),
        ("../../", VALID_VTT, "invalid_filename"),
    ],
)
def test_upload_validation_rejects_invalid_file_inputs(
    filename,
    content,
    error_code,
):
    with pytest.raises(APIError) as error:
        validate_subtitle_upload(filename, content, _manifest_item())

    assert error.value.code == error_code

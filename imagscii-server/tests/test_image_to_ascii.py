import os

from PIL import Image

from ImageToAscii import create_ascii_image


def test_create_ascii_image_writes_jpeg(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    source = tmp_path / "input.png"
    image = Image.new("RGB", (4, 4), (0, 0, 0))
    image.putpixel((2, 2), (255, 255, 255))
    image.save(source)

    name = create_ascii_image(source, 16, 2)

    assert name.endswith(".jpg")
    assert (tmp_path / name).is_file()
    os.remove(tmp_path / name)
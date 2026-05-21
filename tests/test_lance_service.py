from pathlib import Path

from hapa_lance_node.lance_service import LanceService


def test_write_append_inspect_and_search(tmp_path: Path):
    svc = LanceService(tmp_path)
    info = svc.write_records("cards", [{"id": "a", "text": "hello Hapa"}], mode="overwrite")
    assert info.exists
    assert info.rows == 1

    info = svc.write_records("cards", [{"id": "b", "text": "hello Lance"}])
    assert info.rows == 2

    matches = svc.search_text("cards", "lance")
    assert len(matches) == 1
    assert matches[0]["id"] == "b"


def test_ingest_markdown_folder(tmp_path: Path):
    folder = tmp_path / "wiki"
    folder.mkdir()
    (folder / "Page.md").write_text("# Page Title\n\nBody text", encoding="utf-8")

    svc = LanceService(tmp_path / "datasets")
    info = svc.ingest_markdown_folder("wiki", folder, mode="overwrite")
    assert info.rows == 1
    assert info.sample[0]["title"] == "Page Title"


def test_local_embeddings_and_vector_search(tmp_path: Path):
    svc = LanceService(tmp_path)
    records = svc.add_text_embeddings([
        {"id": "wormhole", "text": "wormhole canon cards ingestion"},
        {"id": "architect", "text": "blue architect operations"},
    ])
    info = svc.write_records("embedded-cards", records, mode="overwrite")
    assert info.rows == 2
    assert any(field["name"] == "vector" and "fixed_size_list" in field["type"] for field in info.fields)

    matches = svc.search_vector("embedded-cards", svc.embed_text("canon wormhole"), limit=1)
    assert matches[0]["id"] == "wormhole"
    assert "_distance" in matches[0]

import hashlib
import json
import math
import shutil
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

import lance
import pyarrow as pa

from .config import dataset_root
from .models import DatasetInfo

RESERVED_CARD_DATASETS = {"hapa_card_current", "hapa_card_events", "hapa_card_relationships", "hapa_card_embeddings", "hapa_card_checkpoints"}


class LanceService:
    def __init__(self, root: Optional[Path] = None):
        self.root = root or dataset_root()
        self.root.mkdir(parents=True, exist_ok=True)

    def dataset_uri(self, name: str) -> Path:
        safe = self.safe_name(name)
        return self.root / f"{safe}.lance"

    def safe_name(self, name: str) -> str:
        cleaned = "".join(ch if ch.isalnum() or ch in {"-", "_"} else "-" for ch in name.strip())
        cleaned = cleaned.strip("-_")
        if not cleaned:
            raise ValueError("Dataset name cannot be empty")
        return cleaned

    def list_datasets(self) -> List[DatasetInfo]:
        infos = []
        for path in sorted(self.root.glob("*.lance")):
            infos.append(self.inspect(path.stem, sample_rows=0))
        return infos

    def write_records(self, name: str, records: List[Dict[str, Any]], mode: str = "append") -> DatasetInfo:
        if not records:
            raise ValueError("records cannot be empty")
        safe_name = self.safe_name(name)
        if safe_name in RESERVED_CARD_DATASETS and mode in {"create", "overwrite"}:
            raise ValueError("reserved Card-plane datasets are append-only; use the explicit Overwind rebuild operation")
        uri = self.dataset_uri(name)
        write_mode = "overwrite" if mode in {"create", "overwrite"} or not uri.exists() else "append"
        table = self.records_to_table(records)
        lance.write_dataset(table, str(uri), mode=write_mode)
        return self.inspect(name)

    def records_to_table(self, records: List[Dict[str, Any]]) -> pa.Table:
        normalized = [self.normalize_record(r) for r in records]
        vector_columns = self.detect_vector_columns(normalized)
        if not vector_columns:
            return pa.Table.from_pylist(normalized)

        names = []
        for record in normalized:
            for key in record.keys():
                if key not in names:
                    names.append(key)
        arrays = []
        for name in names:
            values = [record.get(name) for record in normalized]
            if name in vector_columns:
                size = vector_columns[name]
                flat = []
                for value in values:
                    vector = value if isinstance(value, list) else [0.0] * size
                    flat.extend(float(v) for v in vector)
                arrays.append(pa.FixedSizeListArray.from_arrays(pa.array(flat, type=pa.float32()), size))
            else:
                arrays.append(pa.array(values))
        return pa.Table.from_arrays(arrays, names=names)

    def detect_vector_columns(self, records: List[Dict[str, Any]]) -> Dict[str, int]:
        columns: Dict[str, int] = {}
        for key in records[0].keys():
            values = [record.get(key) for record in records if record.get(key) is not None]
            if not values:
                continue
            if all(self.is_numeric_vector(value) for value in values):
                sizes = {len(value) for value in values}
                if len(sizes) == 1:
                    columns[key] = sizes.pop()
        return columns

    def is_numeric_vector(self, value: Any) -> bool:
        return (
            isinstance(value, list)
            and len(value) > 0
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in value)
        )

    def normalize_record(self, record: Dict[str, Any]) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        for key, value in record.items():
            if value is None or isinstance(value, (str, int, float, bool)):
                out[key] = value
            elif isinstance(value, list) and all(isinstance(v, (int, float, bool, str)) or v is None for v in value):
                out[key] = value
            else:
                out[key] = json.dumps(value, ensure_ascii=False)
        return out

    def inspect(self, name: str, sample_rows: int = 5) -> DatasetInfo:
        uri = self.dataset_uri(name)
        if not uri.exists():
            return DatasetInfo(name=self.safe_name(name), uri=str(uri), exists=False)
        ds = lance.dataset(str(uri))
        fields = [{"name": field.name, "type": str(field.type)} for field in ds.schema]
        sample = []
        if sample_rows:
            sample = ds.to_table(limit=sample_rows).to_pylist()
        return DatasetInfo(
            name=self.safe_name(name),
            uri=str(uri),
            exists=True,
            rows=ds.count_rows(),
            versions=len(ds.versions()),
            fields=fields,
            sample=sample,
        )

    def delete(self, name: str) -> bool:
        if self.safe_name(name) in RESERVED_CARD_DATASETS:
            raise ValueError("reserved Card-plane datasets cannot be deleted through the generic API")
        uri = self.dataset_uri(name)
        if not uri.exists():
            return False
        shutil.rmtree(uri)
        return True

    def search_text(self, name: str, query: str, columns: Optional[List[str]] = None, limit: int = 20) -> List[Dict[str, Any]]:
        uri = self.dataset_uri(name)
        if not uri.exists():
            raise FileNotFoundError(f"Dataset not found: {name}")
        q = query.lower().strip()
        if not q:
            return []
        ds = lance.dataset(str(uri))
        rows = ds.to_table().to_pylist()
        if not columns:
            columns = [f.name for f in ds.schema if str(f.type).startswith("string") or str(f.type) == "large_string"]
        matches = []
        for row in rows:
            hit = self.row_text_hit(row, q, columns)
            if hit:
                result = dict(row)
                result["_match"] = hit
                matches.append(self.compact_result(result))
            if len(matches) >= limit:
                break
        return matches

    def row_text_hit(self, row: Dict[str, Any], query: str, columns: List[str]) -> Optional[Dict[str, str]]:
        for column in columns:
            value = str(row.get(column, ""))
            index = value.lower().find(query)
            if index >= 0:
                start = max(0, index - 160)
                end = min(len(value), index + len(query) + 160)
                prefix = "..." if start else ""
                suffix = "..." if end < len(value) else ""
                return {"column": column, "snippet": f"{prefix}{value[start:end].strip()}{suffix}"}
        return None

    def compact_result(self, row: Dict[str, Any]) -> Dict[str, Any]:
        compacted = {}
        for key, value in row.items():
            if isinstance(value, str) and len(value) > 1200:
                compacted[key] = value[:1200].rstrip() + "..."
                compacted[f"{key}_truncated"] = True
            else:
                compacted[key] = value
        return compacted

    def embed_text(self, text: str, dims: int = 64) -> List[float]:
        vector = [0.0] * dims
        for token in text.lower().replace("\n", " ").split():
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            bucket = int.from_bytes(digest[:4], "big") % dims
            vector[bucket] += 1.0
        norm = math.sqrt(sum(v * v for v in vector)) or 1.0
        return [v / norm for v in vector]

    def add_text_embeddings(self, records: List[Dict[str, Any]], text_field: str = "text") -> List[Dict[str, Any]]:
        embedded = []
        for record in records:
            next_record = dict(record)
            next_record["vector"] = self.embed_text(str(next_record.get(text_field, "")))
            next_record["embedding_model"] = "hapa-local-hash-v1"
            embedded.append(next_record)
        return embedded

    def search_vector(
        self,
        name: str,
        vector: List[float],
        vector_column: str = "vector",
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        uri = self.dataset_uri(name)
        if not uri.exists():
            raise FileNotFoundError(f"Dataset not found: {name}")
        ds = lance.dataset(str(uri))
        rows = ds.to_table(nearest={"column": vector_column, "q": vector, "k": limit}).to_pylist()
        return [self.compact_result(row) for row in rows]

    def ingest_jsonl(
        self,
        dataset: str,
        path: Path,
        mode: str = "append",
        limit: Optional[int] = None,
        embed_text: bool = False,
        text_field: str = "text",
    ) -> DatasetInfo:
        records = []
        with path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                records.append(json.loads(line))
                if limit and len(records) >= limit:
                    break
        if embed_text:
            records = self.add_text_embeddings(records, text_field=text_field)
        return self.write_records(dataset, records, mode=mode)

    def ingest_markdown_folder(
        self,
        dataset: str,
        folder: Path,
        mode: str = "append",
        limit: Optional[int] = None,
        embed_text: bool = False,
    ) -> DatasetInfo:
        records = []
        for md in sorted(folder.rglob("*.md")):
            rel = md.relative_to(folder).as_posix()
            text = md.read_text(encoding="utf-8", errors="replace")
            title = rel.rsplit("/", 1)[-1].replace(".md", "")
            for line in text.splitlines():
                if line.startswith("# "):
                    title = line[2:].strip()
                    break
            records.append({
                "id": rel.replace("/", "::"),
                "relative_path": rel,
                "title": title,
                "text": text,
                "source_path": str(md),
                "kind": "markdown",
            })
            if limit and len(records) >= limit:
                break
        if embed_text:
            records = self.add_text_embeddings(records)
        return self.write_records(dataset, records, mode=mode)


import json
from pathlib import Path

from app.discovery.schema_extractor import SchemaExtractor


class SchemaSync:

    def __init__(self, snapshot_dir="catalog/history"):
        self.extractor = SchemaExtractor()
        self.snapshot_dir = Path(snapshot_dir)
        self.snapshot_dir.mkdir(parents=True, exist_ok=True)

    def extract_current_schema(self):
        return self.extractor.extract_schema()

    def save_snapshot(self, schema_data):
        file_path = self.snapshot_dir / "latest_schema.json"

        with open(file_path, "w", encoding="utf-8") as file:
            json.dump(
                schema_data,
                file,
                indent=4
            )

        return file_path

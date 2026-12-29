
from pathlib import Path
import yaml


class CatalogLoader:

    def __init__(self, catalog_dir="catalog"):
        self.catalog_dir = Path(catalog_dir)

    def load_yaml(self, filename):
        file_path = self.catalog_dir / filename

        if not file_path.exists():
            raise FileNotFoundError(f"Catalog file not found: {file_path}")

        with open(file_path, "r", encoding="utf-8") as file:
            data = yaml.safe_load(file)

        return data

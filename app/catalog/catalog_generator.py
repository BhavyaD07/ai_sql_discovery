#This file is responsible for converting Python metadata into YAML files and saving them automatically
from pathlib import Path
import yaml


class CatalogGenerator:

    def __init__(self, catalog_dir="catalog"):
        self.catalog_dir = Path(catalog_dir)
        self.catalog_dir.mkdir(parents=True, exist_ok=True)

    def save_yaml(self, filename, data):
        file_path = self.catalog_dir / filename

        with open(file_path, "w", encoding="utf-8") as file:
            yaml.safe_dump(data,file,sort_keys=False,allow_unicode=True)

        return file_path

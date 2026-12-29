

from sqlalchemy import inspect
from app.database import engine


class SchemaExtractor:

    def __init__(self):
        self.inspector = inspect(engine)

    def get_schemas(self):
        return self.inspector.get_schema_names()

    def get_tables(self, schema_name):
        return self.inspector.get_table_names(schema=schema_name)

    def get_columns(self, table_name, schema_name):
        columns = self.inspector.get_columns(table_name,schema=schema_name)

        column_details = []

        for column in columns:
            column_details.append({
                "name": column["name"],
                "data_type": str(column["type"]),
                "nullable": column["nullable"],
                "default": str(column["default"])
                if column["default"] is not None else None
            })

        return column_details

    def get_primary_keys(self, table_name, schema_name):
        primary_key = self.inspector.get_pk_constraint(table_name,schema=schema_name)

        return primary_key.get("constrained_columns", [])

    def extract_schema(self):
        database_metadata = {}

        for schema_name in self.get_schemas():

            database_metadata[schema_name] = {}

            for table_name in self.get_tables(schema_name):

                columns = self.get_columns(table_name,schema_name)

                primary_keys = self.get_primary_keys(table_name,schema_name)

                database_metadata[schema_name][table_name] = {
                    "columns": columns,
                    "primary_keys": primary_keys
                }

        return database_metadata


class SchemaComparator:

    def compare_schemas(self, old_schema, new_schema):

        differences = {}

        old_tables = set(old_schema.keys())
        new_tables = set(new_schema.keys())

        differences["added_tables"] = list(new_tables - old_tables)

        differences["removed_tables"] = list(old_tables - new_tables)

        differences["modified_tables"] = {}

        for table_name in old_tables & new_tables:

            old_columns = {
                column["name"]: column
                for column in old_schema[table_name]["columns"]
            }

            new_columns = {
                column["name"]: column
                for column in new_schema[table_name]["columns"]
            }

            added_columns = list(
                set(new_columns.keys()) - set(old_columns.keys()))

            removed_columns = list(
                set(old_columns.keys()) - set(new_columns.keys())
            )

            changed_columns = []

            for column_name in old_columns.keys() & new_columns.keys():

                if old_columns[column_name]["data_type"] != new_columns[column_name]["data_type"]:

                    changed_columns.append({
                        "column": column_name,
                        "old_type": old_columns[column_name]["data_type"],
                        "new_type": new_columns[column_name]["data_type"]
                    })

            if added_columns or removed_columns or changed_columns:

                differences["modified_tables"][table_name] = {
                    "added_columns": added_columns,
                    "removed_columns": removed_columns,
                    "changed_columns": changed_columns
                }

        return differences

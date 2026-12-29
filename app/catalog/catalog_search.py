
class CatalogSearch:

    def search_tables(self, catalog_data, keyword):

        results = []

        keyword = keyword.lower()

        for schema_name, tables in catalog_data.items():

            for table_name, table_details in tables.items():

                table_name_match = keyword in table_name.lower()

                column_match = any(
                    keyword in column["name"].lower()
                    for column in table_details.get("columns", [])
                )

                if table_name_match or column_match:

                    results.append({
                        "schema": schema_name,
                        "table": table_name,
                        "columns": table_details.get("columns", [])
                    })

        return results

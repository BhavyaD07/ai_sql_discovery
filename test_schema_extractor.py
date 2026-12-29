from app.discovery.schema_extractor import SchemaExtractor

extractor = SchemaExtractor()

schemas = extractor.get_schemas()

for schema_name in schemas:

    tables = extractor.get_tables(schema_name)

    for table_name in tables:

        print(f"\nTable: {table_name}")

        columns = extractor.get_columns(
            table_name=table_name,
            schema_name=schema_name
        )

        for column in columns:
            print(column)
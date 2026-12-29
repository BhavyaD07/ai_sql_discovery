
from collections import defaultdict
from difflib import SequenceMatcher

from sqlalchemy import (
    inspect,
    MetaData,
    Table,
    select,
    func
)

from app.database import engine


# --------------------------------------------------
# 1. SCHEMA EXTRACTOR
# --------------------------------------------------

class SchemaExtractor:

    def __init__(self):
        self.inspector = inspect(engine)

    def extract_schema(self):

        schema_data = {}

        for schema_name in self.inspector.get_schema_names():

            schema_data[schema_name] = {}

            table_names = self.inspector.get_table_names(
                schema=schema_name
            )

            for table_name in table_names:

                columns = self.inspector.get_columns(
                    table_name,
                    schema=schema_name
                )

                primary_keys = self.inspector.get_pk_constraint(
                    table_name,
                    schema=schema_name
                ).get("constrained_columns", [])

                unique_columns = set()

                for constraint in self.inspector.get_unique_constraints(
                    table_name,
                    schema=schema_name
                ):
                    constrained = constraint.get(
                        "column_names", []
                    )

                    # Only single-column unique constraints
                    # are treated as individual candidate keys.
                    if len(constrained) == 1:
                        unique_columns.add(constrained[0])

                schema_data[schema_name][table_name] = {
                    "columns": [
                        {
                            "name": column["name"],
                            "data_type": str(column["type"]),
                            "nullable": column["nullable"]
                        }
                        for column in columns
                    ],
                    "primary_keys": primary_keys,
                    "unique_columns": list(unique_columns)
                }

        return schema_data


# --------------------------------------------------
# 2. METADATA NORMALIZER
# --------------------------------------------------

class MetadataNormalizer:

    IDENTIFIER_SUFFIXES = (
        "_code",
        "_key",
        "_ref",
        "_no",
        "_id"
    )

    def normalize(self, name):

        name = name.replace("-", "_").lower()

        return name.strip("_")

    def get_base_name(self, name):

        normalized = self.normalize(name)

        for suffix in self.IDENTIFIER_SUFFIXES:

            if normalized.endswith(suffix):
                return normalized[:-len(suffix)]

        return normalized

    def is_identifier(self, column_name):

        normalized = self.normalize(column_name)

        return any(
            normalized.endswith(suffix)
            for suffix in self.IDENTIFIER_SUFFIXES
        )


# --------------------------------------------------
# 3. RELATIONSHIP ANALYZER
# --------------------------------------------------

class RelationshipAnalyzer:

    INTEGER_TYPES = {
        "INTEGER", "INT", "BIGINT", "SMALLINT"
    }

    TEXT_TYPES = {
        "TEXT",
        "VARCHAR",
        "CHARACTER VARYING",
        "CHAR",
        "CHARACTER"
    }

    NUMERIC_TYPES = {
        "NUMERIC",
        "DECIMAL",
        "REAL",
        "DOUBLE PRECISION"
    }

    def get_type_family(self, data_type):

        data_type = data_type.upper().split("(")[0].strip()

        if data_type in self.INTEGER_TYPES:
            return "INTEGER"

        if data_type in self.TEXT_TYPES:
            return "TEXT"

        if data_type in self.NUMERIC_TYPES:
            return "NUMERIC"

        if data_type == "UUID":
            return "UUID"

        if data_type in {"DATE", "TIMESTAMP WITHOUT TIME ZONE",
                         "TIMESTAMP WITH TIME ZONE"}:
            return "DATETIME"

        if data_type == "BOOLEAN":
            return "BOOLEAN"

        return data_type

    def check_data_type_compatibility(
        self, source_column, target_column
    ):

        source_type = self.get_type_family(
            source_column["data_type"]
        )

        target_type = self.get_type_family(
            target_column["data_type"]
        )

        return source_type == target_type

    def name_similarity(self, source_name, target_name):

        if not source_name or not target_name:
            return 0

        if source_name == target_name:
            return 1.0

        sequence_score = SequenceMatcher(
            None, source_name, target_name
        ).ratio()

        # Compare character bigrams as an additional signal.
        source_bigrams = {
            source_name[i:i + 2]
            for i in range(len(source_name) - 1)
        }

        target_bigrams = {
            target_name[i:i + 2]
            for i in range(len(target_name) - 1)
        }

        if source_bigrams or target_bigrams:
            union = source_bigrams | target_bigrams

            bigram_score = (
                len(source_bigrams & target_bigrams) / len(union)
                if union else 0
            )
        else:
            bigram_score = 0

        return max(sequence_score, bigram_score)


# --------------------------------------------------
# 4. RELATIONSHIP CANDIDATE GENERATOR
# --------------------------------------------------

class RelationshipCandidate:

    def __init__(self):

        self.normalizer = MetadataNormalizer()
        self.analyzer = RelationshipAnalyzer()

    def find_candidates(
        self,
        schema_data,
        minimum_name_similarity=0.45,
        max_targets_per_source=30
    ):

        all_columns = []

        # Collect all columns.
        for schema_name, tables in schema_data.items():

            for table_name, table_details in tables.items():

                primary_keys = set(
                    table_details.get("primary_keys", [])
                )

                unique_columns = set(
                    table_details.get("unique_columns", [])
                )

                for column in table_details["columns"]:

                    column_name = column["name"]

                    all_columns.append({
                        "schema": schema_name,
                        "table": table_name,
                        "column": column_name,
                        "data_type": column["data_type"],
                        "base_name": self.normalizer.get_base_name(
                            column_name
                        ),
                        "is_primary_key": (
                            column_name in primary_keys
                        ),
                        "is_unique": (
                            column_name in unique_columns
                        ),
                        "is_identifier": (
                            self.normalizer.is_identifier(
                                column_name
                            )
                        )
                    })

        # A target can be a declared key, a unique column,
        # or an identifier-like column whose uniqueness
        # will be checked against actual database data.
        targets = [
            column for column in all_columns
            if (
                column["is_primary_key"]
                or column["is_unique"]
                or column["is_identifier"]
            )
        ]

        # Build an index using data type and character bigrams.
        # This avoids comparing every source with every target.
        target_index = defaultdict(list)

        for target in targets:

            family = self.analyzer.get_type_family(
                target["data_type"]
            )

            name = target["base_name"]

            bigrams = {
                name[i:i + 2]
                for i in range(len(name) - 1)
            }

            # Very short names need a prefix fallback.
            if not bigrams and name:
                bigrams.add(name[:1])

            for gram in bigrams:
                target_index[(family, gram)].append(target)

        candidates = []

        # Find possible source-to-target pairs.
        for source in all_columns:

            if not source["is_identifier"]:
                continue

            family = self.analyzer.get_type_family(
                source["data_type"]
            )

            source_name = source["base_name"]

            source_bigrams = {
                source_name[i:i + 2]
                for i in range(len(source_name) - 1)
            }

            if not source_bigrams and source_name:
                source_bigrams.add(source_name[:1])

            possible_targets = {}

            for gram in source_bigrams:

                for target in target_index.get(
                    (family, gram), []
                ):
                    key = (
                        target["schema"],
                        target["table"],
                        target["column"]
                    )

                    possible_targets[key] = target

            scored_targets = []

            for target in possible_targets.values():

                # Do not match a column to its own table.
                if (
                    source["schema"] == target["schema"]
                    and source["table"] == target["table"]
                ):
                    continue

                if not self.analyzer.check_data_type_compatibility(
                    source, target
                ):
                    continue

                column_score = self.analyzer.name_similarity(
                    source_name,
                    target["base_name"]
                )

                table_name = self.normalizer.get_base_name(
                    target["table"]
                )

                table_score = self.analyzer.name_similarity(
                    source_name,
                    table_name
                )

                similarity = max(
                    column_score,
                    table_score
                )

                if similarity < minimum_name_similarity:
                    continue

                scored_targets.append((similarity, target))

            # Keep only the strongest name matches per source.
            scored_targets.sort(
                key=lambda item: item[0],
                reverse=True
            )

            for similarity, target in scored_targets[
                :max_targets_per_source
            ]:

                candidates.append({
                    "source_schema": source["schema"],
                    "source_table": source["table"],
                    "source_column": source["column"],
                    "source_type": source["data_type"],

                    "target_schema": target["schema"],
                    "target_table": target["table"],
                    "target_column": target["column"],
                    "target_type": target["data_type"],

                    "name_similarity": round(
                        similarity * 100, 2
                    ),

                    "target_is_primary_key": (
                        target["is_primary_key"]
                    ),

                    "target_is_unique": (
                        target["is_unique"]
                    )
                })

        return candidates


# --------------------------------------------------
# 5. DATA PROFILER
# --------------------------------------------------

class DataProfiler:

    def __init__(self, database_engine):
        self.engine = database_engine
        self.metadata = MetaData()

    def profile_candidate(self, candidate):

        source_table = Table(
            candidate["source_table"],
            self.metadata,
            schema=candidate["source_schema"],
            autoload_with=self.engine
        )

        target_table = Table(
            candidate["target_table"],
            self.metadata,
            schema=candidate["target_schema"],
            autoload_with=self.engine
        )

        source_column = source_table.c[
            candidate["source_column"]
        ]

        target_column = target_table.c[
            candidate["target_column"]
        ]

        # Count distinct, non-null source values.
        source_count_query = select(
            func.count(func.distinct(source_column))
        ).where(source_column.is_not(None))

        # Count distinct, non-null target values.
        target_count_query = select(
            func.count(func.distinct(target_column))
        ).where(target_column.is_not(None))

        # Count all non-null target rows.
        target_rows_query = select(
            func.count()
        ).select_from(target_table).where(
            target_column.is_not(None)
        )

        # Find distinct source values that exist in target.
        matching_values = (
            select(1)
            .select_from(target_table)
            .where(target_column == source_column)
            .exists()
        )

        matching_count_query = select(
            func.count(func.distinct(source_column))
        ).select_from(source_table).where(
            source_column.is_not(None),
            matching_values
        )

        with self.engine.connect() as connection:

            source_count = connection.execute(
                source_count_query
            ).scalar_one()

            target_count = connection.execute(
                target_count_query
            ).scalar_one()

            target_rows = connection.execute(
                target_rows_query
            ).scalar_one()

            matching_count = connection.execute(
                matching_count_query
            ).scalar_one()

        return {
            "source_distinct_count": source_count,
            "target_distinct_count": target_count,
            "target_non_null_rows": target_rows,
            "matching_distinct_count": matching_count
        }


# --------------------------------------------------
# 6. RELATIONSHIP VERIFIER
# --------------------------------------------------

class RelationshipVerifier:

    def verify(self, profile):

        source_count = profile["source_distinct_count"]

        target_count = profile["target_distinct_count"]

        target_rows = profile["target_non_null_rows"]

        matching_count = profile["matching_distinct_count"]

        if source_count == 0:
            source_coverage = 0
        else:
            source_coverage = (
                matching_count / source_count
            ) * 100

        if target_rows == 0:
            target_uniqueness = 0
        else:
            target_uniqueness = (
                target_count / target_rows
            ) * 100

        return {
            "source_coverage": round(source_coverage, 2),
            "target_uniqueness": round(
                target_uniqueness, 2
            )
        }


# --------------------------------------------------
# 7. RELATIONSHIP SCORER
# --------------------------------------------------

class RelationshipScorer:

    def calculate_score(
        self,
        candidate,
        verification
    ):

        name_score = candidate["name_similarity"]

        coverage_score = verification["source_coverage"]

        uniqueness_score = verification["target_uniqueness"]

        # A weighted heuristic, not a statistical probability.
        score = (
            name_score * 0.25
            + coverage_score * 0.50
            + uniqueness_score * 0.25
        )

        return round(score, 2)


# --------------------------------------------------
# 8. RELATIONSHIP DISCOVERY ORCHESTRATOR
# --------------------------------------------------

class RelationshipDiscovery:

    def __init__(self):

        self.extractor = SchemaExtractor()

        self.candidate_finder = RelationshipCandidate()

        self.profiler = DataProfiler(engine)

        self.verifier = RelationshipVerifier()

        self.scorer = RelationshipScorer()

    def discover_relationships(self):

        print("Step 1: Extracting database schema...")

        schema_data = self.extractor.extract_schema()

        print("Step 2: Finding candidate relationships...")

        candidates = self.candidate_finder.find_candidates(
            schema_data
        )

        print(f"Found {len(candidates)} candidates.")

        results = []

        print("Step 3: Profiling and verifying candidates...")

        for index, candidate in enumerate(candidates, start=1):

            try:

                profile = self.profiler.profile_candidate(
                    candidate
                )

                verification = self.verifier.verify(profile)

                score = self.scorer.calculate_score(
                    candidate,
                    verification
                )

                result = {
                    **candidate,
                    **profile,
                    **verification,
                    "confidence_score": score
                }

                # Initial review categories.
                if (
                    verification["target_uniqueness"] < 99
                    or verification["source_coverage"] < 80
                ):
                    status = "needs_review"

                elif score >= 90:
                    status = "strong_candidate"

                elif score >= 75:
                    status = "possible_candidate"

                else:
                    status = "weak_candidate"

                result["status"] = status

                results.append(result)

            except Exception as error:

                print(
                    f"Could not profile "
                    f"{candidate['source_table']}."
                    f"{candidate['source_column']} -> "
                    f"{candidate['target_table']}."
                    f"{candidate['target_column']}: {error}"
                )

            if index % 100 == 0:
                print(
                    f"Processed {index}/{len(candidates)} "
                    "candidates."
                )

        # Show strongest candidates first.
        results.sort(
            key=lambda item: item["confidence_score"],
            reverse=True
        )

        print("Relationship discovery completed.")

        return results

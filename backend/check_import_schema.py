
import pandas as pd
from sqlalchemy import text
from app.core.db import get_engine

path = "../data/occupational_knowledge_base_verified_v1_0.xlsx"

sheet_to_table = {
    "SKILL_GROUP": "skill_groups",
    "CAREER": "careers",
    "OCCUPATION": "occupations",
    "SKILL": "skills",
    "CAREER_OCCUPATION": "career_occupations",
    "CAREER_SKILL": "career_skills",
    "SKKNI_STANDARD": "skkni_standards",
    "COMPETENCY_UNIT": "competency_units",
    "OCCUPATION_COMPETENCY": "occupation_competencies",
    "COMPETENCY_SKILL": "competency_skills",
    "TECHNOLOGY": "technologies",
    "TASK": "tasks",
    "PROVENANCE": "provenance",
    "OCCUPATION_SOURCE_MAPPING": "occupation_source_mapping",
    "SKILL_SOURCE_EVIDENCE": "skill_source_evidence",
    "ETL_TRANSFORM_LOG": "etl_transform_log",
}

engine = get_engine()

with engine.connect() as conn:
    db = conn.execute(text("SELECT current_database()")).scalar()
    print("Connected database:", db)

    if db != "career_intelligence_e2e_test":
        raise RuntimeError("STOP: database bukan database pengujian!")

    for sheet, table in sheet_to_table.items():
        if sheet == "ETL_TRANSFORM_LOG":
            df = pd.read_excel(path, sheet_name=sheet, nrows=0)
        else:
            df = pd.read_excel(path, sheet_name=sheet, nrows=0)

        db_columns = conn.execute(text("""
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name = :table
            ORDER BY ordinal_position
        """), {"table": table}).scalars().all()

        source = set(df.columns)
        target = set(db_columns)

        # Beberapa kolom dihapus atau digabungkan oleh importer.
        if sheet in ("CAREER_SKILL", "COMPETENCY_SKILL"):
            source.discard("skill_name")

        if sheet == "SKKNI_STANDARD":
            source.update(
                ["unit_inventory_status", "unit_count_in_dataset",
                 "evidence_basis", "action"]
            )

        missing = source - target
        extra = target - source

        print(f"\n{sheet} -> {table}")
        print("  Source columns missing in DB:", sorted(missing))
        print("  DB columns absent from source:", sorted(extra))

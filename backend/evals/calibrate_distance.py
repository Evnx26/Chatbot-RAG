"""Pick MAX_DISTANCE (app/rag/graph.py) from data. Run from backend/ after the eval FAQ
has been uploaded (run_eval.py does that) and with a real NVIDIA key in ../.env:

    uv run python evals/calibrate_distance.py

For every eval question it prints the distance to the nearest Toko Demo chunk. A good
threshold sits between the farthest answerable question and the nearest trap; when the
two overlap, the LLM grader (not the threshold) has to reject the trap.
"""

import json
import os
import sys
from pathlib import Path

from dotenv import dotenv_values

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent))

env = {**dotenv_values(ROOT / ".env"), **os.environ}
for key in ("NVIDIA_API_KEY", "LLM_MODEL", "EMBEDDING_MODEL"):
    os.environ.setdefault(key, env.get(key) or "")

from sqlalchemy import create_engine, text  # noqa: E402

from app.ai import models  # noqa: E402


def main() -> None:
    url = (
        f"postgresql+psycopg://{env['POSTGRES_USER']}:{env['POSTGRES_PASSWORD']}"
        f"@localhost:{env.get('DB_HOST_PORT', '5433')}/{env['POSTGRES_DB']}"
    )
    questions = json.loads((HERE / "toko_demo_questions.json").read_text(encoding="utf-8"))
    engine = create_engine(url)  # owner role: reads across Businesses, so filter explicitly
    rows = []
    with engine.connect() as conn:
        for q in questions:
            vector = "[" + ",".join(str(x) for x in models.embed_query(q["question"])) + "]"
            distance = conn.execute(
                text(
                    "SELECT min(c.embedding <=> CAST(:v AS vector)) FROM knowledge_chunk c "
                    "JOIN business b ON b.id = c.business_id WHERE b.slug = 'toko-demo'"
                ),
                {"v": vector},
            ).scalar_one()
            rows.append((q["kind"], q["id"], float(distance), q["question"]))
    for kind, qid, distance, question in sorted(rows, key=lambda r: r[2]):
        print(f"{distance:.3f}  {kind:10} {qid}  {question}")

    answerable = [d for k, _, d, _ in rows if k == "answerable"]
    traps = [d for k, _, d, _ in rows if k == "trap"]
    print(f"\nfarthest answerable: {max(answerable):.3f}   nearest trap: {min(traps):.3f}")
    if max(answerable) < min(traps):
        print(f"separable: a threshold of about {(max(answerable) + min(traps)) / 2:.2f} splits them")
    else:
        print("overlap: keep MAX_DISTANCE above the farthest answerable and let the grader reject traps")


if __name__ == "__main__":
    main()

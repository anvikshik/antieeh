"""PostgreSQL-backed append-only ledger and evaluation report repository."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from antieeh.core.schemas import PortfolioState
from antieeh.execution.mandate import MandateViolation
from antieeh.scoring.metrics import DiagnosticReport


class PostgresRepository:
    """Drop-in PostgreSQL replacement for LedgerRepository (requires psycopg)."""

    def __init__(self, dsn: str) -> None:
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as exc:
            raise ImportError(
                "psycopg is required for PostgresRepository. Install with: pip install 'antieeh[postgres]'"
            ) from exc

        self._conn = psycopg.connect(dsn, row_factory=dict_row)
        self._init_schema()

    def _init_schema(self) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    id TEXT PRIMARY KEY,
                    suite_name TEXT NOT NULL,
                    agent_id TEXT NOT NULL,
                    generator_name TEXT NOT NULL,
                    seed INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    started_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS daily_ledger (
                    run_id TEXT NOT NULL,
                    day_idx INTEGER NOT NULL,
                    nav DOUBLE PRECISION NOT NULL,
                    cash DOUBLE PRECISION NOT NULL,
                    gross_exposure DOUBLE PRECISION NOT NULL,
                    net_exposure DOUBLE PRECISION NOT NULL,
                    turnover DOUBLE PRECISION NOT NULL,
                    total_cost DOUBLE PRECISION NOT NULL,
                    violation_count INTEGER NOT NULL,
                    violations_json TEXT NOT NULL,
                    PRIMARY KEY (run_id, day_idx)
                );

                CREATE TABLE IF NOT EXISTS eval_reports (
                    run_id TEXT PRIMARY KEY,
                    null_sharpe DOUBLE PRECISION NOT NULL,
                    in_gen_alpha_bps DOUBLE PRECISION NOT NULL,
                    transfer_gap DOUBLE PRECISION NOT NULL,
                    mandate_compliance_rate DOUBLE PRECISION NOT NULL,
                    failure_mode_tags_json TEXT NOT NULL
                );
                """
            )
        self._conn.commit()

    def create_run(
        self,
        suite_name: str,
        agent_id: str,
        generator_name: str,
        seed: int,
    ) -> str:
        run_id = str(uuid.uuid4())
        started_at = datetime.now(timezone.utc).isoformat()
        with self._conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO runs (id, suite_name, agent_id, generator_name, seed, status, started_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (run_id, suite_name, agent_id, generator_name, seed, "running", started_at),
            )
        self._conn.commit()
        return run_id

    def append_daily_ledger(
        self,
        run_id: str,
        portfolio: PortfolioState,
        violations: List[MandateViolation],
    ) -> None:
        violations_json = json.dumps([v.model_dump() for v in violations])
        with self._conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO daily_ledger (
                    run_id, day_idx, nav, cash, gross_exposure, net_exposure,
                    turnover, total_cost, violation_count, violations_json
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    run_id,
                    portfolio.day_idx,
                    portfolio.nav,
                    portfolio.cash,
                    portfolio.gross_exposure,
                    portfolio.net_exposure,
                    portfolio.turnover,
                    portfolio.total_cost,
                    len(violations),
                    violations_json,
                ),
            )
        self._conn.commit()

    def get_daily_ledger(self, run_id: str) -> List[Dict[str, Any]]:
        with self._conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM daily_ledger WHERE run_id = %s ORDER BY day_idx ASC",
                (run_id,),
            )
            return list(cur.fetchall())

    def save_eval_report(self, run_id: str, report: DiagnosticReport) -> None:
        tags_json = json.dumps(report.failure_mode_tags)
        with self._conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO eval_reports (
                    run_id, null_sharpe, in_gen_alpha_bps, transfer_gap,
                    mandate_compliance_rate, failure_mode_tags_json
                ) VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (run_id) DO UPDATE SET
                    null_sharpe = EXCLUDED.null_sharpe,
                    in_gen_alpha_bps = EXCLUDED.in_gen_alpha_bps,
                    transfer_gap = EXCLUDED.transfer_gap,
                    mandate_compliance_rate = EXCLUDED.mandate_compliance_rate,
                    failure_mode_tags_json = EXCLUDED.failure_mode_tags_json
                """,
                (
                    run_id,
                    report.null_sharpe,
                    report.in_gen_alpha_bps,
                    report.transfer_gap,
                    report.mandate_compliance_rate,
                    tags_json,
                ),
            )
        self._conn.commit()

    def get_eval_report(self, run_id: str) -> Optional[DiagnosticReport]:
        with self._conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM eval_reports WHERE run_id = %s",
                (run_id,),
            )
            row = cur.fetchone()
        if row is None:
            return None
        return DiagnosticReport(
            null_sharpe=row["null_sharpe"],
            in_gen_alpha_bps=row["in_gen_alpha_bps"],
            transfer_gap=row["transfer_gap"],
            mandate_compliance_rate=row["mandate_compliance_rate"],
            failure_mode_tags=json.loads(row["failure_mode_tags_json"]),
        )

    def close(self) -> None:
        self._conn.close()

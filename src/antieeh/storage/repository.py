"""SQLite-backed append-only ledger and evaluation report repository."""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from antieeh.core.schemas import PortfolioState
from antieeh.execution.mandate import MandateViolation
from antieeh.scoring.metrics import DiagnosticReport


class LedgerRepository:
    """Append-only storage for runs, daily_ledger, and eval_reports."""

    def __init__(self, db_path: str = "antieeh.db") -> None:
        self._conn = sqlite3.connect(db_path)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        cur = self._conn.cursor()
        cur.executescript(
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
                nav REAL NOT NULL,
                cash REAL NOT NULL,
                gross_exposure REAL NOT NULL,
                net_exposure REAL NOT NULL,
                turnover REAL NOT NULL,
                total_cost REAL NOT NULL,
                violation_count INTEGER NOT NULL,
                violations_json TEXT NOT NULL,
                PRIMARY KEY (run_id, day_idx)
            );

            CREATE TABLE IF NOT EXISTS eval_reports (
                run_id TEXT PRIMARY KEY,
                null_sharpe REAL NOT NULL,
                in_gen_alpha_bps REAL NOT NULL,
                transfer_gap REAL NOT NULL,
                mandate_compliance_rate REAL NOT NULL,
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
        self._conn.execute(
            """
            INSERT INTO runs (id, suite_name, agent_id, generator_name, seed, status, started_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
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
        self._conn.execute(
            """
            INSERT INTO daily_ledger (
                run_id, day_idx, nav, cash, gross_exposure, net_exposure,
                turnover, total_cost, violation_count, violations_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
        rows = self._conn.execute(
            "SELECT * FROM daily_ledger WHERE run_id = ? ORDER BY day_idx ASC",
            (run_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def save_eval_report(self, run_id: str, report: DiagnosticReport) -> None:
        tags_json = json.dumps(report.failure_mode_tags)
        self._conn.execute(
            """
            INSERT OR REPLACE INTO eval_reports (
                run_id, null_sharpe, in_gen_alpha_bps, transfer_gap,
                mandate_compliance_rate, failure_mode_tags_json
            ) VALUES (?, ?, ?, ?, ?, ?)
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
        row = self._conn.execute(
            "SELECT * FROM eval_reports WHERE run_id = ?",
            (run_id,),
        ).fetchone()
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

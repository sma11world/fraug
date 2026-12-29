"""Monthly spend: an append-only JSONL ledger and the cap check made before every paid call."""

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

# Sums of float prices drift (0.1 * 3 != 0.3); anything under a hundredth of a cent is noise.
_EPSILON = 1e-6


@dataclass(frozen=True)
class Spend:
    month: str  # "2026-11"
    spent_usd: float
    cap_usd: float

    @property
    def left_usd(self) -> float:
        return max(0.0, self.cap_usd - self.spent_usd)


def month_of(now: datetime) -> str:
    return now.strftime("%Y-%m")


def read_spend(ledger: Path, *, cap_usd: float, now: datetime) -> Spend:
    """Sum this month's ledger entries. A missing ledger means nothing spent yet."""
    month = month_of(now)
    spent = 0.0
    if ledger.exists():
        for number, line in enumerate(ledger.read_text().splitlines(), start=1):
            if not line.strip():
                continue
            try:
                entry = json.loads(line)
                if entry["month"] == month:
                    spent += float(entry["cost_usd"])
            except (ValueError, KeyError, TypeError) as error:
                raise ValueError(f"{ledger} line {number} is unreadable: {error}") from error
    return Spend(month=month, spent_usd=spent, cap_usd=cap_usd)


def check_cap(spend: Spend, run_cost_usd: float) -> str | None:
    """Return a reason the run must not happen, or None if it may."""
    if spend.spent_usd + run_cost_usd > spend.cap_usd + _EPSILON:
        return (
            f"This run would cost ${run_cost_usd:.2f} and pass the ${spend.cap_usd:.0f} "
            f"monthly cap (${spend.left_usd:.2f} left this month)."
        )
    return None


def record(
    ledger: Path,
    *,
    now: datetime,
    model: str,
    images: int,
    cost_usd: float,
    meme_id: str | None = None,
) -> None:
    """Append one paid call to the ledger."""
    ledger.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "time": now.isoformat(timespec="seconds"),
        "month": month_of(now),
        "model": model,
        "images": images,
        "cost_usd": round(cost_usd, 6),
        "meme": meme_id,
    }
    with ledger.open("a") as f:
        f.write(json.dumps(entry) + "\n")


# --- fal credit balance --------------------------------------------------------------------
# The page can't read the fal account, so you enter the balance now and then; between
# entries it is estimated as that number minus everything logged since.


def save_balance(path: Path, *, usd: float, now: datetime) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"usd": round(usd, 2), "as_of": now.isoformat(timespec="seconds")}))


def estimated_balance(path: Path, ledger: Path) -> dict | None:
    """{"usd": estimate, "entered_usd", "as_of"} or None if no balance was entered yet."""
    if not path.exists():
        return None
    snapshot = json.loads(path.read_text())
    as_of = snapshot["as_of"]
    spent = 0.0
    if ledger.exists():
        for line in ledger.read_text().splitlines():
            if line.strip():
                entry = json.loads(line)
                if entry["time"] > as_of:
                    spent += float(entry["cost_usd"])
    return {
        "usd": round(snapshot["usd"] - spent, 2),
        "entered_usd": snapshot["usd"],
        "as_of": as_of,
    }

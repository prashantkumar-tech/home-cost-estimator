#!/usr/bin/env python3
"""Home Cost Estimator — CLI entry point."""
from dotenv import load_dotenv
load_dotenv()

from orchestrator import approve, start, reply


def _print_estimate(estimate, critique_result) -> None:
    print("\n" + "=" * 60)
    print("COST ESTIMATE")
    print("=" * 60)
    print(f"Project:  {estimate.project_type.value.capitalize()}")
    print(f"Location: {estimate.city}")
    print()
    print(f"  Low:  ${estimate.low:,.0f}")
    print(f"  Mid:  ${estimate.mid:,.0f}")
    print(f"  High: ${estimate.high:,.0f}")
    print()
    print("Labor breakdown:")
    print(f"  {estimate.labor.hours:.1f} hrs × ${estimate.labor.hourly_rate}/hr = ${estimate.labor.subtotal:,.0f}")
    print()
    print("Materials:")
    for item in estimate.materials.line_items:
        print(f"  {item.description}: ${item.total:,.0f}")
    print(f"  Subtotal: ${estimate.materials.subtotal:,.0f}")
    print()
    print(f"Summary: {estimate.summary}")
    print()

    if critique_result.validated:
        print("Validation: PASSED")
    else:
        print("Validation: FLAGGED")
        for flag in critique_result.flags:
            print(f"  ! {flag}")
        if critique_result.adjusted_mid:
            print(f"  Adjusted: ${critique_result.adjusted_low:,.0f} – ${critique_result.adjusted_mid:,.0f} – ${critique_result.adjusted_high:,.0f}")

    if critique_result.explanation:
        print(f"  Note: {critique_result.explanation}")
    print("=" * 60)


def _handle_review(session_id: str, turn) -> "TurnResult":
    """Pause for human review of a flagged estimate. Returns the approved TurnResult."""
    print("\n" + "!" * 60)
    print("REVIEW REQUIRED — CritiqueAgent flagged this estimate")
    print("!" * 60)
    _print_estimate(turn.estimate, turn.critique)

    print("\nOptions:")
    print("  [approve]  Accept the estimate as-is")
    print("  [edit]     Override the low / mid / high numbers")
    print()

    while True:
        choice = input("Your decision: ").strip().lower()

        if choice == "approve":
            return approve(session_id)

        if choice == "edit":
            try:
                low  = float(input("  New low  ($): ").strip())
                mid  = float(input("  New mid  ($): ").strip())
                high = float(input("  New high ($): ").strip())
                if not (low <= mid <= high):
                    print("  Low must be ≤ mid ≤ high. Try again.")
                    continue
                return approve(session_id, override={"low": low, "mid": mid, "high": high})
            except ValueError:
                print("  Invalid number. Try again.")
                continue

        print("  Please type 'approve' or 'edit'.")


def main() -> None:
    print("Home Cost Estimator")
    print("Describe your project (painting or cleaning):")
    print()
    user_input = input("You: ").strip()
    if not user_input:
        print("No input provided. Exiting.")
        return

    session_id, turn = start(user_input)

    while turn.status == "question":
        print(f"\nAssistant: {turn.question}")
        user_reply = input("You: ").strip()
        turn = reply(session_id, user_reply)

    if turn.status == "awaiting_review":
        turn = _handle_review(session_id, turn)

    _print_estimate(turn.estimate, turn.critique)
    if turn.trace_path:
        print(f"\nTrace saved → open in browser: {turn.trace_path}")


if __name__ == "__main__":
    main()

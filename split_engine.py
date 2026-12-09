from decimal import Decimal, ROUND_HALF_UP


def calculate_allocations(salary_amount, rules):
    if salary_amount <= 0:
        raise ValueError("Salary amount must be greater than zero.")

    original_salary = salary_amount
    remaining = salary_amount
    allocations = []

    active_rules = sorted(
        (rule for rule in rules if rule.is_active),
        key=lambda rule: (rule.priority, rule.created_at)
    )

    for rule in active_rules:

        if rule.allocation_type == "fixed":
            requested_amount = rule.allocation_value

        else:
            requested_amount = (
                original_salary * rule.allocation_value / Decimal("100")
            ).quantize(
                Decimal("0.01"),
                rounding=ROUND_HALF_UP
            )

        if requested_amount <= remaining:
            remaining -= requested_amount
            status = "successful"
            allocated_amount = requested_amount

        else:
            status = "skipped_insufficient_funds"
            allocated_amount = Decimal("0.00")

        allocations.append({
            "rule_id": rule.id,
            "rule_name": rule.name,
            "requested_amount": requested_amount,
            "allocated_amount": allocated_amount,
            "available_amount": remaining + allocated_amount,
            "status": status
        })

    return {
        "original_salary": original_salary,
        "total_allocated": original_salary - remaining,
        "remaining": remaining,
        "allocations": allocations
    }
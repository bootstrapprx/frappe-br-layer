"""First-party development rehearsal. No gateway, posting or public endpoints."""

from copy import deepcopy

DAY = 86400


def require(condition):
    if not condition:
        raise ValueError("Invalid commercial transition")


def amount(value):
    require(type(value) is int and 0 < value <= 9007199254740991)
    return value


def move(lot, source, target, value):
    amount(value)
    require(lot[source] >= value)
    lot[source] -= value
    lot[target] += value
    assert (
        sum(lot[k] for k in ("available", "reserved", "consumed", "returned"))
        == lot["paid"]
    )


class Practice:
    """Replay a single issuer's immutable commands in commit order."""

    def __init__(self, issuer):
        self.issuer = issuer
        self.orders = {}
        self.lots = {}
        self.transfers = {}
        self.cases = {}
        self.monthly = {}
        self.notices = []
        self.movements = []
        self.receipts = {}
        self.delinquent = None
        self.closed = None
        self.deadline_owner = None

    def apply(self, command):
        c = deepcopy(command)
        require(
            c["issuer"] == self.issuer
            and c["actor"]
            and c["operation"]
            and c["evidence"]
        )
        require(type(c["version"]) is int and c["version"] > 0)
        key = c["operation"]
        if key in self.receipts:
            original, result = self.receipts[key]
            require(original == c)
            return deepcopy(result)
        # Fail atomically even when exercising the reducer without a database.
        draft = deepcopy(self)
        result = draft.transition(c)
        draft.receipts[key] = (c, deepcopy(result))
        self.__dict__.update(draft.__dict__)
        return result

    def free(self, payer):
        return sum(l["available"] for l in self.lots.values() if l["payer"] == payer)

    def lifecycle(self, now):
        if self.closed is not None:
            return "closed"
        if self.delinquent is None:
            return "active"
        days = (now - self.delinquent) // DAY
        return "grace" if days < 7 else "suspended" if days < 37 else "wind_down"

    def transition(self, c):
        action, key, now = c["action"], c["request"], c["at"]
        payer, entity = c["payer"], c["entity"]
        state = self.lifecycle(now)
        if action == "delinquent":
            require(state == "active" and c["deadline_owner"])
            self.delinquent = now
            self.deadline_owner = c["deadline_owner"]
            return "grace"
        if action == "reactivate":
            require(state in ("grace", "suspended") and c["settled"])
            self.delinquent = None
            return "active"
        if action == "close":
            require(state == "wind_down" and c["inventory"] and self.deadline_owner)
            self.closed = now
            return now + 90 * DAY
        if action in ("quote", "monthly", "hold", "accept", "reserve", "authorize"):
            require(state == "active")
        if action == "quote":
            require(key not in self.orders and entity not in self.monthly)
            require(
                all(
                    c[k]
                    for k in (
                        "scope",
                        "terms",
                        "crc",
                        "supplier",
                        "beneficiary",
                        "professional",
                        "service",
                    )
                )
            )
            require(
                sum(amount(x) for x in c["milestones"].values()) == amount(c["price"])
            )
            self.orders[key] = dict(
                c,
                status="quoted",
                expires=now + 7 * DAY,
                allocations={},
                delivered={},
                recognized=0,
                consumed=0,
                origins=[],
                due=0,
            )
            return "quoted"
        if action == "monthly":
            require(
                c["coverage"]
                and c["mandate"]
                and c["approved"]
                and entity not in self.monthly
            )
            self.monthly[entity] = c
            for order in self.orders.values():
                if order["entity"] == entity and order["status"] in (
                    "reserved",
                    "pending",
                    "quoted",
                ):
                    self.cancel(order)
                    self.notices.append(order["request"])
            return "monthly"
        o = self.orders[key]
        require(
            (payer, entity, c["version"]) == (o["payer"], o["entity"], o["version"])
        )
        if action == "accept":
            require(
                o["status"] == "quoted"
                and now < o["expires"]
                and entity not in self.monthly
            )
            o.update(status="pending", accepted=now)
            return "pending"
        if action == "hold":
            require(
                o["status"] == "pending" and not o.get("hold") and now < o["expires"]
            )
            require(c["capacity"] and entity not in self.monthly)
            o.update(
                hold=min(now + DAY, o["expires"]),
                due=max(0, o["price"] - self.free(payer)),
            )
            return o["due"]
        if action == "capacity_denied":
            require(o["status"] == "pending" and c["decision"])
            self.cancel(o)
            return "return"
        if action == "bank":
            return self.bank(o, c)
        if action == "reserve":
            require(
                o["status"] == "pending"
                and o.get("hold")
                and c["capacity"]
                and c["mandate"]
            )
            require(entity not in self.monthly and now < o["expires"])
            if now >= o["hold"] and not c.get("revalidated"):
                self.cancel(o)
                return "return"
            return self.reserve(o, now)
        if action == "tick":
            if o["status"] == "pending" and o.get("hold") and now >= o["hold"]:
                self.cancel(o)
            if o["status"] == "reserved":
                if now >= o["expiry"]:
                    self.cancel(o)
                elif now >= o["expiry"] - 2 * DAY and key not in self.notices:
                    self.notices.append(key)
            return o["status"]
        if action in ("authorize", "deliver", "progress", "cancel"):
            require(
                not any(
                    not d["won"]
                    and any(request == key for request, _ in d["allocations"])
                    for d in self.cases.values()
                )
            )
        if action == "authorize":
            require(
                o["status"] == "reserved"
                and now < o["expiry"]
                and entity not in self.monthly
            )
            require(c["approved"] and c["ready"] and c["mandate"] and c["coverage"])
            require(sum(o["allocations"].values()) == o["price"])
            o.update(status="authorized", authorization=c["evidence"])
            return "authorized"
        if action == "progress":
            require(o["status"] == "authorized" and c["policy"])
            require(o["recognized"] <= amount(c["gross"]) <= o["price"])
            o["recognized"] = c["gross"]
            return o["recognized"]
        if action == "deliver":
            require(o["status"] == "authorized" and c["approved"])
            milestone = c["milestone"]
            require(milestone not in o["delivered"])
            value = o["milestones"][milestone]
            o["delivered"][milestone] = c["evidence"]
            self.consume(o, value, "delivery")
            if o["consumed"] == o["price"]:
                o["status"] = "closed"
            return value
        if action == "cancel":
            require(o["status"] in ("quoted", "pending", "reserved", "authorized"))
            if (
                c.get("fee")
                and c.get("validated_clause")
                and c.get("approved")
                and not c.get("withdrawal")
            ):
                self.consume(o, amount(c["fee"]), "cancellation")
            self.cancel(o)
            return o["consumed"]
        if action in ("dispute", "won"):
            return self.dispute(o, c)
        if action == "reverse_delivery":
            require(
                c["approved"] and o["delivered"].get(c["milestone"]) == c["original"]
            )
            adjustments = o.setdefault("reversals", {})
            milestone = c["milestone"]
            require(milestone not in adjustments)
            value = o["milestones"][milestone]
            adjustments[milestone] = value
            self.movements.append(("revenue_reversal", key, c["original"], -value))
            return value
        if action == "request_refund":
            require(self.lots[key]["available"] and not o.get("refund_requested"))
            o["refund_requested"] = c["evidence"]
            return "requested"
        if action == "refund":
            require(c["approved"] and c["origin"] in o["origins"])
            transfer = self.transfers[c["origin"]]
            value = amount(c["amount"])
            require(value <= transfer["return_due"])
            transfer["return_due"] -= value
            self.movements.append(("refund", c["origin"], value))
            return value
        if action == "release_refund":
            require(c["approved"] and c["origin"] in o["origins"])
            transfer = self.transfers[c["origin"]]
            value = amount(c["amount"])
            require(value <= transfer["funded"])
            move(self.lots[key], "available", "returned", value)
            transfer["funded"] -= value
            transfer["return_due"] += value
            return value
        raise ValueError("Unknown action")

    def bank(self, o, c):
        require(
            c["bank_evidence"]
            and c["approved"]
            and c["beneficiary"] == o["beneficiary"]
        )
        ref, value = c["transfer"], amount(c["amount"])
        require(ref and o.get("hold") and o["due"])
        if ref in self.transfers:
            t = self.transfers[ref]
            require((t["request"], t["amount"]) == (o["request"], value))
            return "duplicate"
        previous = sum(self.transfers[k]["amount"] for k in o["origins"])
        self.transfers[ref] = {
            "request": o["request"],
            "amount": value,
            "return_due": value,
            "funded": 0,
        }
        o["origins"].append(ref)
        if o["status"] != "pending" or self.lifecycle(c["at"]) != "active":
            return "return"
        if c["at"] >= o["expires"] or (
            c["at"] >= o["hold"]
            and (
                0 < previous < o["due"] or value < o["due"] or not c.get("revalidated")
            )
        ):
            self.cancel(o)
            return "return"
        return "complete" if previous + value >= o["due"] else "incomplete"

    def reserve(self, o, now):
        key = o["request"]
        due = max(0, o["price"] - self.free(o["payer"]))
        require(
            due <= o["due"]
            and sum(self.transfers[k]["amount"] for k in o["origins"]) >= due
        )
        if due:
            self.lots[key] = {
                "payer": o["payer"],
                "paid": due,
                "available": due,
                "reserved": 0,
                "consumed": 0,
                "returned": 0,
                "receivable": 0,
            }
            remaining = due
            for ref in o["origins"]:
                t = self.transfers[ref]
                part = min(remaining, t["return_due"])
                t["funded"] = part
                t["return_due"] -= part
                remaining -= part
            require(remaining == 0)
        remaining = o["price"]
        for ref, lot in self.lots.items():
            if lot["payer"] == o["payer"] and remaining and lot["available"]:
                part = min(remaining, lot["available"])
                move(lot, "available", "reserved", part)
                o["allocations"][ref] = part
                remaining -= part
        require(remaining == 0)
        o.update(status="reserved", reserved_at=now, expiry=now + 7 * DAY)
        return "reserved"

    def consume(self, o, value, kind):
        remaining = value
        for ref, balance in o["allocations"].items():
            part = min(balance, remaining)
            if part:
                move(self.lots[ref], "reserved", "consumed", part)
                o["allocations"][ref] -= part
                self.movements.append((kind, o["request"], ref, part))
                remaining -= part
        require(remaining == 0)
        o["consumed"] += value
        o["recognized"] = max(o["recognized"], o["consumed"])

    def cancel(self, o):
        for ref, value in o["allocations"].items():
            if value:
                move(self.lots[ref], "reserved", "available", value)
                o["allocations"][ref] = 0
        o["status"] = "cancelled"

    def dispute(self, o, c):
        key, case = o["request"], c["case"]
        lot = self.lots[key]
        if c["action"] == "won":
            d = self.cases[case]
            require(d["lot"] == key)
            if d["won"]:
                return "duplicate"
            for request, value in d["allocations"]:
                target = self.orders[request]
                if target["status"] == "cancelled":
                    # Expiry or monthly conversion released this reservation while frozen.
                    move(lot, "returned", "available", value)
                else:
                    require(target["status"] in ("reserved", "authorized"))
                    move(lot, "returned", "reserved", value)
                    target["allocations"][key] += value
            if d["free"]:
                move(lot, "returned", "available", d["free"])
            lot["receivable"] -= d["debt"]
            d["won"] = True
            return "restored"
        value = amount(c["amount"])
        require(case and c["assessment"])
        if case in self.cases:
            require(
                (self.cases[case]["lot"], self.cases[case]["amount"]) == (key, value)
            )
            return "duplicate"
        free = min(lot["available"], value)
        if free:
            move(lot, "available", "returned", free)
        remaining = value - free
        allocations = []
        candidates = [x for x in self.orders.values() if x["allocations"].get(key)]
        for target in sorted(
            candidates, key=lambda x: (x["status"] == "authorized", -x["reserved_at"])
        ):
            part = min(remaining, target["allocations"][key])
            if part:
                move(lot, "reserved", "returned", part)
                target["allocations"][key] -= part
                allocations.append((target["request"], part))
                remaining -= part
        require(remaining <= lot["consumed"] - lot["receivable"])
        lot["receivable"] += remaining
        self.cases[case] = {
            "lot": key,
            "amount": value,
            "free": free,
            "allocations": allocations,
            "debt": remaining,
            "won": False,
        }
        return remaining

    def reconcile(self, payer, ledger, final=False):
        orders = [o for o in self.orders.values() if o["payer"] == payer]
        expected = {"free": self.free(payer)}
        for o in orders:
            delta = o["recognized"] - o["consumed"]
            if final or o["status"] in ("closed", "cancelled"):
                require(delta == 0)
            expected[o["request"]] = sum(o["allocations"].values()) - delta
        require(expected == ledger)
        return sum(expected.values())


def review_close(practice, payer, snapshot, policy, at):
    """Compare independently supplied extracts. No journal entries are posted."""
    require(policy["approved_by"] and policy["version"] and policy["effective"] <= at)
    require(
        policy["issuer"] == practice.issuer == snapshot["issuer"]
        and snapshot["payer"] == payer
    )
    require(snapshot["currency"] == "BRL" and snapshot["policy"] == policy["version"])
    exceptions = []
    bank = {}
    for ref, t in practice.transfers.items():
        order = practice.orders[t["request"]]
        if order["payer"] != payer:
            continue
        bank[ref] = t["amount"]
        if t["return_due"]:
            exceptions.append(("return", ref))
        if not snapshot["tax_review"].get(ref):
            exceptions.append(("tax", ref))
    if bank != snapshot["bank"]:
        exceptions.append(("bank", payer))
    postings = {}
    seen = set()
    for entry in snapshot["postings"]:
        ref = entry["reference"]
        if ref in seen or entry["account"] != policy["liability_account"]:
            exceptions.append(("posting", ref))
            continue
        seen.add(ref)
        scope = entry["scope"]
        require(type(entry["gross"]) is int)
        postings[scope] = postings.get(scope, 0) + entry["gross"]
    try:
        practice.reconcile(payer, postings)
    except ValueError:
        exceptions.append(("liability", payer))
    for key, order in practice.orders.items():
        if order["payer"] != payer:
            continue
        if snapshot["performance"].get(key) != order["recognized"]:
            exceptions.append(("performance", key))
        if order.get("reversals"):
            exceptions.append(("reversal", key))
    for case, d in practice.cases.items():
        if not d["won"] and practice.lots[d["lot"]]["payer"] == payer:
            exceptions.append(("dispute", case))
    return exceptions

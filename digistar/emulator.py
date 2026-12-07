import random
import uuid

INGREDIENTS = [("Силос", 3000), ("Сенаж", 1800), ("Комбикорм", 900), ("Добавки", 100)]
PHASES = ["empty", "silage", "haylage", "concentrate", "additives", "mixing", "group_a", "group_b", "complete"]


class Emulator:
    def __init__(self, duration=180, seed=None):
        self.duration = max(18, float(duration))
        self.random = random.Random(seed)
        self.cycle = -1

    def sample(self, elapsed):
        cycle = int(elapsed / self.duration)
        if cycle != self.cycle:
            self.cycle = cycle
            self.session_id = str(uuid.uuid4())
            # Operator overshoot and underload, stable within each batch.
            self.actual = [round(plan * (1 + self.random.uniform(-0.045, 0.065)), 1) for _, plan in INGREDIENTS]
        progress = elapsed % self.duration / self.duration * len(PHASES)
        index = min(int(progress), len(PHASES) - 1)
        fraction = progress - index
        levels = [0]
        for amount in self.actual:
            levels.append(levels[-1] + amount)
        total = levels[-1]
        levels += [total, total * .48, 35, 35]
        start = levels[max(0, index - 1)]
        end = levels[index]
        weight = start + (end - start) * fraction + self.random.gauss(0, 1.2)
        fact = [amount if index > i + 1 else amount * fraction if index == i + 1 else 0 for i, amount in enumerate(self.actual)]
        return {
            "weight_kg": round(max(0, weight), 1), "phase": PHASES[index],
            "session_id": self.session_id, "recipe": "Дойное стадо · базовый TMR",
            "ingredients": [{"name": name, "plan": plan, "actual": round(actual, 1)} for (name, plan), actual in zip(INGREDIENTS, fact)],
            "groups": [{"name": "Группа A", "plan": 3000, "actual": round(total * .52 * (fraction if index == 6 else 1 if index > 6 else 0), 1)},
                       {"name": "Группа B", "plan": 2765, "actual": round((total * .48 - 35) * (fraction if index == 7 else 1 if index > 7 else 0), 1)}],
        }

from datetime import date


class AgentTools:
    def __init__(self) -> None:
        self.actions: list[str] = []

    def get_today(self) -> str:
        today = date.today().isoformat()
        self.actions.append(f"get_today() -> {today}")
        return today
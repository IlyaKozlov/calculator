from abc import ABC, abstractmethod


class AbstractDb(ABC):
    @abstractmethod
    def history_save(
        self, first_number: float, operation: str, second_number: float, user_id: int
    ):
        raise NotImplementedError

    @abstractmethod
    def history_load(
        self, user_id: int, operation: str | None = None
    ) -> list[dict]:
        raise NotImplementedError

    @abstractmethod
    def history_clear(self, user_id: int):
        raise NotImplementedError

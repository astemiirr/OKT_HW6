from ru.hse.OperationResponse import OperationResponse


class OperationException(Exception):
    def __init__(self, resp: OperationResponse):
        super().__init__(str(resp))
        self.response = resp

    def to_result_string(self) -> str:
        return self.response.to_result_string()

    def __str__(self) -> str:
        return str(self.response)

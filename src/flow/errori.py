"""Errori di flow: ogni errore dice la causa e il comando che lo risolve."""

OK = 0
DA_SISTEMARE = 1
USO = 2
PRECONDIZIONE = 3
CONFLITTO = 4
SERVIZIO = 5


class ErroreFlow(Exception):
    def __init__(self, causa: str, rimedio: str, codice: int = PRECONDIZIONE):
        super().__init__(causa)
        self.causa = causa
        self.rimedio = rimedio
        self.codice = codice

    def come_dati(self) -> dict:
        return {"errore": self.causa, "rimedio": self.rimedio, "codice": self.codice}

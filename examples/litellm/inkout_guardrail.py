from inkout.integrations.litellm import InkoutGuardrail


class Guardrail(InkoutGuardrail):
    def __init__(self, **kwargs):
        super().__init__(regions=["US", "EU", "IN"], **kwargs)

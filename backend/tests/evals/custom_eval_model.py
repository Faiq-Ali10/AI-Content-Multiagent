import os
from typing import Optional

from deepeval.models.base_model import DeepEvalBaseLLM
from langchain_groq import ChatGroq


class GroqEvalModel(DeepEvalBaseLLM):
    """
    A custom evaluation model wrapper that allows DeepEval to use Groq
    (via LangChain) as the LLM-as-a-judge instead of defaulting to OpenAI.
    """

    def __init__(self, model_name: str = "llama-3.1-8b-instant", api_key: Optional[str] = None):
        # We don't call super().__init__() because DeepEvalBaseLLM doesn't require it
        # or expects a specific model string we manage ourselves.
        self.model_name = model_name
        self.api_key = api_key or os.environ.get("GROQ_API_KEY")
        self._chat_model = ChatGroq(
            model=self.model_name,
            api_key=self.api_key,
            temperature=0.0,  # Zero temperature for deterministic judging
            max_retries=5
        )

    def load_model(self):
        """Returns the underlying ChatGroq instance."""
        return self._chat_model

    def generate(self, prompt: str) -> str:
        """Synchronous generation method required by DeepEval."""
        chat_model = self.load_model()
        response = chat_model.invoke(prompt)
        return str(response.content).strip()

    async def a_generate(self, prompt: str) -> str:
        """Asynchronous generation method required by DeepEval."""
        chat_model = self.load_model()
        response = await chat_model.ainvoke(prompt)
        return str(response.content).strip()

    def get_model_name(self) -> str:
        """Returns the name of the model being used."""
        return self.model_name

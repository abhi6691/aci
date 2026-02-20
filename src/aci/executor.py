"""Code Interpreter invocation and EventStream response parsing."""

from dataclasses import dataclass, field
from typing import Any, Optional

from botocore.exceptions import ClientError

from .client import AWSClient


@dataclass
class ExecutionResult:
    """Structured result from a Code Interpreter invocation.

    Attributes:
        output: Text output from code execution (executionOutput).
        error: Error message if execution failed (executionError).
        is_error: True if executionError was present or execution timed out.
        agent_text: Agent's natural language response from chunk events.
        files: Generated files as list of dicts: [{'name': str, 'bytes': bytes}].
        timed_out: True if executionTimeout flag was set.
    """

    output: str
    error: Optional[str] = None
    is_error: bool = False
    agent_text: str = ""
    files: list = field(default_factory=list)
    timed_out: bool = False


class Executor:
    """Invokes Code Interpreter via invoke_inline_agent and parses the EventStream response.

    Uses AWSClient for bedrock-agent-runtime API calls. Sends user input to
    the AMAZON.CodeInterpreter action group and extracts code output, errors,
    agent text, generated files, and timeout status from the response stream.
    """

    def __init__(
        self,
        client: AWSClient,
        foundation_model: str = "anthropic.claude-3-5-sonnet-20241022-v2:0",
    ) -> None:
        self.client = client
        self.foundation_model = foundation_model
        self._instruction = (
            "You are a code execution assistant. When the user provides a command "
            "or code, execute it using the Code Interpreter tool and return the "
            "output exactly as produced. Do not add explanatory text unless the "
            "user asks for it."
        )

    def invoke(self, input_text: str, session_id: str) -> ExecutionResult:
        """Invoke Code Interpreter with the given input text.

        Args:
            input_text: The user command or code to execute.
            session_id: Session identifier for multi-turn conversation.

        Returns:
            ExecutionResult with parsed output, errors, files, and metadata.

        Raises:
            RuntimeError: On access denied, validation errors, throttling,
                or other AWS API errors.
        """
        try:
            response = self.client.bedrock_agent_runtime.invoke_inline_agent(
                sessionId=session_id,
                foundationModel=self.foundation_model,
                instruction=self._instruction,
                inputText=input_text,
                actionGroups=[
                    {
                        "actionGroupName": "CodeInterpreter",
                        "parentActionGroupSignature": "AMAZON.CodeInterpreter",
                    }
                ],
                enableTrace=True,
            )
            return self._parse_event_stream(response["completion"])
        except ClientError as e:
            error_code = e.response["Error"]["Code"]
            error_message = e.response["Error"]["Message"]

            if error_code == "AccessDeniedException":
                raise RuntimeError(
                    "Access denied. Ensure your IAM policy allows "
                    "bedrock:InvokeInlineAgent action."
                ) from e
            elif error_code == "ValidationException":
                raise RuntimeError(
                    f"Validation error: {error_message}. "
                    "Check session ID format and model availability."
                ) from e
            elif error_code == "ThrottlingException":
                raise RuntimeError(
                    "Request throttled. The adaptive retry policy has been "
                    "exhausted. Try again shortly."
                ) from e
            else:
                raise RuntimeError(
                    f"AWS API error ({error_code}): {error_message}"
                ) from e

    def _parse_event_stream(self, event_stream: Any) -> ExecutionResult:
        """Parse the invoke_inline_agent EventStream into an ExecutionResult.

        Extracts:
        - chunk events: agent's natural language response text
        - trace events: code execution output, errors, and timeout status
        - files events: generated files (plots, data files, etc.)
        """
        agent_text_parts: list[str] = []
        output_parts: list[str] = []
        error_parts: list[str] = []
        files: list[dict] = []
        timed_out = False

        for event in event_stream:
            # Agent response text chunks
            if "chunk" in event:
                chunk_bytes = event["chunk"].get("bytes", b"")
                if chunk_bytes:
                    agent_text_parts.append(chunk_bytes.decode("utf-8"))

            # Execution traces with code output
            if "trace" in event:
                ci_output = (
                    event.get("trace", {})
                    .get("trace", {})
                    .get("orchestrationTrace", {})
                    .get("observation", {})
                    .get("codeInterpreterInvocationOutput", {})
                )
                if ci_output:
                    if "executionOutput" in ci_output:
                        output_parts.append(ci_output["executionOutput"])
                    if "executionError" in ci_output:
                        error_parts.append(ci_output["executionError"])
                    if ci_output.get("executionTimeout"):
                        timed_out = True

            # Generated files
            if "files" in event:
                for f in event["files"].get("files", []):
                    files.append({"name": f["name"], "bytes": f["bytes"]})

        agent_text = "".join(agent_text_parts)
        output = "\n".join(output_parts) if output_parts else ""
        error = "\n".join(error_parts) if error_parts else None
        is_error = error is not None or timed_out

        return ExecutionResult(
            output=output,
            error=error,
            is_error=is_error,
            agent_text=agent_text,
            files=files,
            timed_out=timed_out,
        )

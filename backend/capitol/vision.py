"""Reads scanned or handwritten filings with Claude. Opt-in, because each call costs money."""
import base64

from . import config
from .schemas import ParsedFiling

PROMPT = """This is a scanned U.S. Congressional Periodic Transaction Report. Extract every transaction row.

- Copy what the form says. If a field is illegible, use null where the schema allows it. If a row's asset, type, date \
or amount can't be read, leave the row out and add 1 to unread_rows.
- The amount columns are lettered checkboxes for dollar ranges. Return the bounds of the ticked range.
- Give a ticker only when it is written on the form. Do not infer one from the company name.
- Owner codes: SP is Spouse, JT is Joint, DC is Dependent, blank is Self.
- asset_type is the two-letter House code (ST for stock, OP for options, GS for government securities), or null."""


class VisionFailed(RuntimeError):
    pass


def parse_scan(pdf: bytes) -> ParsedFiling:
    import anthropic
    from pydantic import ValidationError

    client = anthropic.Anthropic()
    try:
        response = client.messages.parse(
            model=config.VISION_MODEL,
            max_tokens=16000,
            output_config={"effort": "medium"},
            messages=[{"role": "user", "content": [
                {"type": "document", "source": {"type": "base64", "media_type": "application/pdf",
                                                "data": base64.standard_b64encode(pdf).decode()}},
                {"type": "text", "text": PROMPT},
            ]}],
            output_format=ParsedFiling,
        )
    except ValidationError as e:
        raise VisionFailed(f"output did not match the schema: {e.error_count()} errors") from e
    except anthropic.APIStatusError as e:
        raise VisionFailed(f"Claude API returned {e.status_code}: {e.message}") from e
    except anthropic.APIConnectionError as e:
        raise VisionFailed("could not reach the Claude API") from e
    if response.stop_reason != "end_turn" or response.parsed_output is None:
        raise VisionFailed(f"no usable output: {response.stop_reason}")
    return response.parsed_output

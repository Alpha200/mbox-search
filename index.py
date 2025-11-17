import os
import sys
import hashlib
from pathlib import Path
from email.header import decode_header
from email.parser import BytesParser
from email.policy import default
from email.utils import parsedate_to_datetime
from typing import Generator
import meilisearch
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Meilisearch configuration
MEILISEARCH_URL = os.getenv("MEILISEARCH_URL", "http://localhost:7700")
MEILISEARCH_API_KEY = os.getenv("MEILISEARCH_API_KEY", "zAWBmMM6uqNzVD0F7qDT9wZt-3fnhw-_GLvADieC65U")
MEILISEARCH_INDEX = "emails"


def decode_header_value(header_value: str) -> str:
    """Safely decode email header values that may be encoded."""
    if not header_value:
        return ""
    try:
        decoded_parts = []
        for text, charset in decode_header(header_value):
            if isinstance(text, bytes):
                charset = charset or "utf-8"
                try:
                    decoded_parts.append(text.decode(charset, errors="replace"))
                except Exception:
                    decoded_parts.append(text.decode("utf-8", errors="replace"))
            else:
                decoded_parts.append(str(text))
        return "".join(decoded_parts)
    except Exception:
        return str(header_value)


def parse_email_date(date_str: str) -> str:
    """Parse email date string and return ISO 8601 format for sorting.

    Args:
        date_str: Email date string (e.g., "Mon, 17 Nov 2025 10:30:00 +0000")

    Returns:
        ISO 8601 formatted string (e.g., "2025-11-17T10:30:00+00:00") for sorting,
        or empty string if parsing fails
    """
    if not date_str:
        return ""

    try:
        dt = parsedate_to_datetime(date_str)
        return dt.isoformat()
    except Exception:
        return ""


def extract_email_content(message) -> str:
    """Extract the full text content from an email message, preferring HTML."""
    html_content = []
    plain_content = []

    if message.is_multipart():
        for part in message.walk():
            content_type = part.get_content_type()
            try:
                payload = part.get_payload(decode=True)
                charset = part.get_content_charset() or "utf-8"
                decoded = payload.decode(charset, errors="replace")

                if content_type == "text/html":
                    html_content.append(decoded)
                elif content_type == "text/plain":
                    plain_content.append(decoded)
            except Exception:
                pass
    else:
        try:
            payload = message.get_payload(decode=True)
            if isinstance(payload, bytes):
                charset = message.get_content_charset() or "utf-8"
                decoded = payload.decode(charset, errors="replace")
            else:
                decoded = str(payload)

            content_type = message.get_content_type()
            if content_type == "text/html":
                html_content.append(decoded)
            else:
                plain_content.append(decoded)
        except Exception:
            pass

    # Prefer HTML content if available, otherwise use plain text
    if html_content:
        return "\n".join(html_content)
    return "\n".join(plain_content)


def message_to_email_doc(message, mbox_path: Path, message_index: int) -> dict:
    """Convert a parsed email message to an email document."""
    # Extract key metadata
    subject = message.get("Subject", "No Subject")
    subject = decode_header_value(subject)

    from_addr = message.get("From", "Unknown")
    from_addr = decode_header_value(from_addr)

    to_addr = message.get("To", "")
    to_addr = decode_header_value(to_addr)

    cc_addr = message.get("Cc", "")
    cc_addr = decode_header_value(cc_addr)

    date_str = message.get("Date", "")
    date_timestamp = parse_email_date(date_str)

    # Extract email content
    content = extract_email_content(message)

    # Create a unique ID based on file, message index, and content hash
    email_id = hashlib.sha256(
        f"{mbox_path}:{message_index}:{subject}:{from_addr}".encode()
    ).hexdigest()[:16]

    return {
        "id": email_id,
        "subject": subject,
        "from": from_addr,
        "to": to_addr,
        "cc": cc_addr,
        "date": date_timestamp,
        "date_str": date_str,
        "content": content,
        "source_file": str(mbox_path),
        "message_index": message_index,
    }


def parse_mbox_file(mbox_path: Path) -> Generator[dict, None, None]:
    """Parse an mbox file and yield email documents."""
    try:
        parser = BytesParser(policy=default)
        message_index = 0

        # Open file in binary mode to handle any encoding
        with open(str(mbox_path), 'rb') as f:
            current_message_lines = []
            for line in f:
                # Check if this is the start of a new message (mbox format)
                if line.startswith(b'From ') and current_message_lines:
                    # Parse the accumulated message
                    try:
                        message_bytes = b''.join(current_message_lines)
                        message = parser.parsebytes(message_bytes)
                        email_doc = message_to_email_doc(message, mbox_path, message_index)
                        yield email_doc
                        message_index += 1

                        # Log progress every 100 emails
                        if message_index % 100 == 0:
                            print(f"  ⊙ Processed {message_index} emails...", file=sys.stderr)
                    except Exception as e:
                        print(f"Error parsing message {message_index} in {mbox_path}: {e}", file=sys.stderr)

                    current_message_lines = [line]
                else:
                    current_message_lines.append(line)

            # Don't forget the last message
            if current_message_lines:
                try:
                    message_bytes = b''.join(current_message_lines)
                    message = parser.parsebytes(message_bytes)
                    email_doc = message_to_email_doc(message, mbox_path, message_index)
                    yield email_doc
                    message_index += 1
                except Exception as e:
                    print(f"Error parsing message {message_index} in {mbox_path}: {e}", file=sys.stderr)
    except Exception as e:
        print(f"Error reading mbox file {mbox_path}: {e}", file=sys.stderr)


def index_mbox_file(file_path: Path, client: meilisearch.Client, batch_size: int = 1000) -> int:
    """Index a specific mbox file into Meilisearch in batches."""
    if not file_path.exists():
        print(f"Error: File '{file_path}' does not exist", file=sys.stderr)
        return 0

    if not file_path.is_file():
        print(f"Error: '{file_path}' is not a file", file=sys.stderr)
        return 0

    print(f"Indexing {file_path}...")

    indexed_count = 0
    batch = []

    try:
        for email_doc in parse_mbox_file(file_path):
            batch.append(email_doc)

            # Index when batch reaches the batch size
            if len(batch) >= batch_size:
                try:
                    response = client.index(MEILISEARCH_INDEX).add_documents(batch)
                    indexed_count += len(batch)
                    print(f"  ⊙ Indexed {indexed_count} emails so far...", file=sys.stderr)
                    batch = []
                except Exception as e:
                    print(f"  ✗ Error indexing batch: {e}", file=sys.stderr)
                    return indexed_count

        # Index remaining emails in the final batch
        if batch:
            try:
                response = client.index(MEILISEARCH_INDEX).add_documents(batch)
                indexed_count += len(batch)
                print(f"  ✓ Indexed {indexed_count} emails from {file_path.name}")
            except Exception as e:
                print(f"  ✗ Error indexing final batch: {e}", file=sys.stderr)

        return indexed_count
    except Exception as e:
        print(f"  ✗ Error processing {file_path}: {e}", file=sys.stderr)
        return indexed_count


def setup_index(client: meilisearch.Client) -> None:
    """Configure the Meilisearch index with searchable and filterable attributes."""
    try:
        # Check if index exists, if not create it
        try:
            index = client.get_index(MEILISEARCH_INDEX)
        except Exception:
            print(f"Creating index '{MEILISEARCH_INDEX}'...")
            client.create_index(MEILISEARCH_INDEX, {"primaryKey": "id"})
            index = client.get_index(MEILISEARCH_INDEX)

        # Configure searchable attributes
        searchable_attributes = ["subject", "from", "to", "cc", "content"]
        index.update_searchable_attributes(searchable_attributes)

        # Configure filterable attributes
        filterable_attributes = ["date", "from", "to", "source_file"]
        index.update_filterable_attributes(filterable_attributes)

        # Configure sortable attributes
        sortable_attributes = ["date"]
        index.update_sortable_attributes(sortable_attributes)

        # Disable typo tolerance for more accurate results
        index.update_typo_tolerance({
            "enabled": False,
        })

        print(f"✓ Index '{MEILISEARCH_INDEX}' configured")
    except Exception as e:
        print(f"Error configuring index: {e}", file=sys.stderr)


def main():
    """Main entry point."""
    if len(sys.argv) < 2:
        print("Usage: python index.py <path_to_mbox_file>")
        sys.exit(1)

    file_path = Path(sys.argv[1])

    if not file_path.exists():
        print(f"Error: File '{file_path}' does not exist", file=sys.stderr)
        sys.exit(1)

    if not file_path.is_file():
        print(f"Error: '{file_path}' is not a file", file=sys.stderr)
        sys.exit(1)

    print(f"Connecting to Meilisearch at {MEILISEARCH_URL}...")
    try:
        client = meilisearch.Client(MEILISEARCH_URL, MEILISEARCH_API_KEY)
        # Test connection
        client.health()
        print("✓ Connected to Meilisearch")
    except Exception as e:
        print(f"✗ Failed to connect to Meilisearch: {e}", file=sys.stderr)
        sys.exit(1)

    # Setup the index
    setup_index(client)

    # Index the mbox file
    print(f"\nIndexing mbox file: {file_path}")
    total = index_mbox_file(file_path, client)

    print(f"\n✓ Indexing complete! Total emails indexed: {total}")
    print(f"Meilisearch index: {MEILISEARCH_INDEX}")
    print(f"Access at: {MEILISEARCH_URL}")


if __name__ == "__main__":
    main()

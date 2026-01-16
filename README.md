# Creator Contact Extraction Tool

A lightweight Python automation tool that extracts contact details from YouTube, Instagram, and X (Twitter) creators. Designed for content agencies, talent managers, and marketing teams needing creator outreach databases.

## Features

- **Multi-Platform Support**: Extract from YouTube, Instagram, and X (Twitter)
- **Contact Extraction**: Emails, phone numbers, websites, monetization links
- **Smart Deduplication**: Merge data from multiple platforms per creator
- **CSV Export**: Clean, structured output ready for CRM import
- **Interactive Mode**: Easy URL-by-URL extraction
- **Batch Processing**: Process multiple URLs from a file

## Installation

### Prerequisites
- Python 3.9+
- Chrome browser (for Selenium)

### Setup

```bash
# Clone or download the project
cd "Creator Contract Extraction Tool"

# Create virtual environment (recommended)
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # Linux/Mac

# Install dependencies
pip install -r requirements.txt
```

## Usage

### Single URL Extraction

```bash
python main.py --url https://youtube.com/@creator
```

### Multiple URLs

```bash
python main.py --url https://youtube.com/@creator1 --url https://instagram.com/creator2
```

### From File

Create a text file with URLs (one per line):

```text
# urls.txt
https://youtube.com/@mkbhd
https://instagram.com/mkbhd
https://x.com/mkbhd
```

Then run:

```bash
python main.py --file urls.txt --output creators.csv
```

### Interactive Mode

```bash
python main.py --interactive
```

This opens a prompt where you can enter URLs one at a time, then export when done.

## Command Line Options

| Option | Description |
|--------|-------------|
| `-u, --url URL` | Profile URL to extract (can be used multiple times) |
| `-f, --file FILE` | File containing URLs (one per line) |
| `-o, --output FILE` | Output CSV filename |
| `-i, --interactive` | Run in interactive mode |
| `--no-selenium` | Disable Selenium (limited functionality) |
| `--no-dedupe` | Disable deduplication |
| `--append FILE` | Append to existing CSV file |
| `-v, --verbose` | Enable verbose logging |
| `--log-file` | Enable logging to file |

## Output Format

The tool generates CSV files with the following columns:

| Column | Description |
|--------|-------------|
| Creator Name | Display name or username |
| YouTube URL | YouTube channel link |
| Instagram URL | Instagram profile link |
| X URL | X/Twitter profile link |
| Email | Extracted email address(es) |
| Phone | Extracted phone number(s) |
| Patreon Link | Patreon or similar monetization link |
| Website | Personal website URL |
| Other Contact | Additional contact methods |
| Data Collected | Timestamp of extraction |
| Source Platform | Which platform(s) data came from |

## Project Structure

```
creator_extractor/
├── main.py                  # Entry point & CLI
├── config.py                # Settings & headers
├── requirements.txt         # Dependencies
├── README.md                # This file
├── .windsurfrules.md        # Development guidelines
├── extractors/
│   ├── __init__.py
│   ├── youtube_scraper.py   # YouTube extraction
│   ├── instagram_scraper.py # Instagram extraction
│   └── x_scraper.py         # X/Twitter extraction
├── utils/
│   ├── __init__.py
│   ├── validators.py        # Email/URL validation
│   ├── data_cleaner.py      # Deduplication & cleaning
│   └── csv_export.py        # CSV output
├── output/                  # Generated CSV files
└── logs/                    # Log files
```

## Configuration

Edit `config.py` to customize:

- **Request delays**: `DELAY_BETWEEN_REQUESTS` (default: 2.5 seconds)
- **Timeouts**: `REQUEST_TIMEOUT`, `SELENIUM_PAGE_LOAD_TIMEOUT`
- **Headless mode**: `SELENIUM_HEADLESS` (default: True)
- **Output directory**: `OUTPUT_DIR`

## Platform-Specific Notes

### YouTube
- Extracts from channel About page
- Finds linked social media in description
- Captures business email if publicly listed

### Instagram
- Requires Selenium for full functionality
- Extracts bio text and links
- May be limited by Instagram's anti-scraping measures

### X (Twitter)
- Extracts bio, website link, and pinned tweet
- Handles both twitter.com and x.com URLs

## Troubleshooting

### Chrome Driver Issues
The tool uses `webdriver-manager` to auto-install ChromeDriver. If issues occur:

```bash
pip install --upgrade webdriver-manager
```

### Rate Limiting
If you encounter rate limiting:
1. Increase `DELAY_BETWEEN_REQUESTS` in `config.py`
2. Process fewer URLs per session
3. Use `--no-selenium` for basic extraction

### Missing Data
Not all profiles have public contact information. The tool will:
- Log warnings for inaccessible profiles
- Continue processing remaining URLs
- Mark empty fields in CSV output

## Legal & Ethical Considerations

- Only collects **publicly visible** information
- Implements respectful rate limiting
- Does not bypass login requirements
- Users are responsible for compliance with platform ToS
- Intended for legitimate business outreach only

## License

MIT License - See LICENSE file for details.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make changes with tests
4. Submit a pull request

---

**Version**: 1.0.0  
**Last Updated**: January 2026

# Review Analyzer AI

A powerful Streamlit web application that analyzes customer reviews using OpenAI's GPT-4 to extract actionable insights, patterns, and valuable customer quotes ("golden nuggets") for marketing purposes.

![Python](https://img.shields.io/badge/python-v3.8+-blue.svg)
![Streamlit](https://img.shields.io/badge/streamlit-1.32.2-red.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)

## Features

- **Bulk Review Processing**: Analyze multiple Excel files containing customer reviews
- **AI-Powered Analysis**: Uses OpenAI GPT-4 for intelligent pattern recognition
- **12 Category Framework**: Extracts insights across comprehensive categories including:
  - Product Quality Issues
  - Packaging & Shipping Experiences
  - Health Benefits & Use Cases
  - Value for Money Judgments
  - Authenticity Concerns & Trust Signals
  - Taste, Texture & Sensory Descriptions
  - Competitor Comparisons
  - Unexpected Uses & Discoveries
  - Customer Service Experiences
  - Usage Patterns & Frequency
  - Gift-Giving & Special Occasions
  - Product Education Gaps

- **Golden Nuggets Extraction**: Captures exact customer language for marketing use
- **Batch Processing**: Processes reviews in batches of 10 for optimal performance
- **Debug Logging**: View API interactions and troubleshoot issues
- **Beautiful Reports**: Well-formatted output with boxed display for easy reading
- **Export Options**: Copy results directly or save as formatted text

## Live Demo

🚀 **[Try the app on Streamlit Community Cloud](https://review-analyzer-ai.streamlit.app/)**

## Prerequisites

- Python 3.8 or higher
- OpenAI API key with GPT-4 access
- Excel files with customer reviews

## Deployment Options

### Option 1: Deploy on Streamlit Community Cloud (Recommended)

1. Fork this repository to your GitHub account
2. Sign up for free at [share.streamlit.io](https://share.streamlit.io)
3. Click "New app" and select your forked repository
4. Set the main file path to `app.py`
5. Click "Deploy"
6. Once deployed, enter your OpenAI API key in the sidebar to start analyzing

### Option 2: Run Locally

1. Clone the repository:
```bash
git clone https://github.com/yourusername/review-analyzer-ai.git
cd review-analyzer-ai
```

2. Install required packages:
```bash
pip install -r requirements.txt
```

3. Run the application:
```bash
streamlit run app.py
```

## Excel File Format

Your Excel files must contain the following columns:
- **Content**: The review text (required)
- **Rating**: Star rating, typically 1-5 (required)
- **Title**: Review title (optional)
- **ASIN**: Product identifier (optional)

## Usage

1. **Launch the App**: Run `streamlit run app.py`
2. **Enter API Key**: Input your OpenAI API key in the sidebar
3. **Upload Instructions**: Either use the default analysis framework or upload your custom instructions
4. **Upload Excel Files**: Select one or more Excel files containing reviews
5. **Start Analysis**: Click "Start Analysis" and wait for processing
6. **View Results**: Review the formatted insights with customer quotes
7. **Export**: Copy the results or download as a text file

## Configuration

### Analysis Instructions

The app comes with a comprehensive default analysis framework. You can customize it by modifying the instructions in the sidebar. The framework analyzes reviews across 12 key categories to extract:

- Specific patterns and trends
- Exact customer quotes
- Context for each quote
- Frequency of mentions

### API Settings

- **Model**: Uses GPT-4 (gpt-4o) by default
- **Max Tokens**: 2000 per request
- **Timeout**: 60 seconds per API call
- **Batch Size**: 10 reviews per batch

## Output Format

The app generates a structured report with:

```
## Category Name

"Exact customer quote that captures the insight"

*Context: Brief description of what this reveals*

"Another relevant quote from a different customer"

*Context: What this tells us about customer perception*
```

Each category groups related quotes in gray boxes with clear visual hierarchy.

## Troubleshooting

### Common Issues

1. **Timeout Errors**: The app has a 60-second timeout. If you encounter timeouts:
   - Reduce the batch size
   - Check your internet connection
   - Ensure your API key has sufficient credits

2. **Format Issues**: If output formatting looks wrong:
   - The app automatically fixes common formatting issues
   - Check the debug logs for raw API responses

3. **API Errors**: 
   - Verify your OpenAI API key is valid
   - Ensure you have GPT-4 access
   - Check your API usage limits

### Debug Mode

Toggle "Show Debug Logs" in the sidebar to view:
- API request details
- Raw responses
- Processing times
- Error messages

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Acknowledgments

- Built with [Streamlit](https://streamlit.io/)
- Powered by [OpenAI GPT-4](https://openai.com/)
- Designed for extracting customer voice for marketing insights

## Support

For issues, questions, or suggestions, please open an issue on GitHub.
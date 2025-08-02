import streamlit as st
import pandas as pd
import requests
import json
from datetime import datetime
import time
from collections import defaultdict
import traceback

# Page config
st.set_page_config(
    page_title="Review Analyzer (OpenAI GPT-4)",
    page_icon="🍯",
    layout="wide"
)

# Initialize session state
if 'analysis_complete' not in st.session_state:
    st.session_state.analysis_complete = False
if 'report_content' not in st.session_state:
    st.session_state.report_content = ""
if 'debug_logs' not in st.session_state:
    st.session_state.debug_logs = []
if 'stop_analysis' not in st.session_state:
    st.session_state.stop_analysis = False
if 'analysis_in_progress' not in st.session_state:
    st.session_state.analysis_in_progress = False

def log_debug(message, level="INFO"):
    """Add a debug log entry"""
    timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
    log_entry = f"[{timestamp}] [{level}] {message}"
    st.session_state.debug_logs.append(log_entry)

def call_openai_api(api_key, prompt, model="gpt-4o", max_tokens=2000):
    """Call OpenAI API directly using requests"""
    
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    data = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": "You are an expert review analyst specializing in extracting actionable insights and memorable customer quotes from product reviews."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        "max_tokens": max_tokens,
        "temperature": 0.3
    }
    
    # Log the API call
    log_debug(f"Calling OpenAI API with model={model}, max_tokens={max_tokens}")
    log_debug(f"Prompt length: {len(prompt)} characters")
    
    start_time = time.time()
    
    try:
        response = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers=headers,
            json=data,
            timeout=60
        )
        
        elapsed = time.time() - start_time
        log_debug(f"API response received in {elapsed:.2f}s - Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            tokens_used = result.get('usage', {})
            log_debug(f"Tokens used - Prompt: {tokens_used.get('prompt_tokens', 'N/A')}, Completion: {tokens_used.get('completion_tokens', 'N/A')}, Total: {tokens_used.get('total_tokens', 'N/A')}")
            return result['choices'][0]['message']['content']
        else:
            error_msg = f"API Error {response.status_code}: {response.text}"
            log_debug(error_msg, "ERROR")
            st.error(error_msg)
            return None
            
    except requests.exceptions.Timeout:
        error_msg = "Request timed out after 60 seconds - try reducing batch size or using a faster model"
        log_debug(error_msg, "ERROR")
        st.error(error_msg)
        return None
    except Exception as e:
        error_msg = f"Request failed: {str(e)}"
        log_debug(f"{error_msg}\n{traceback.format_exc()}", "ERROR")
        st.error(error_msg)
        return None

def extract_insights_from_batch(api_key, instructions, reviews_text, model="gpt-4o"):
    """Extract insights from a batch of reviews"""
    
    prompt = f"""
{instructions}

You MUST format your response EXACTLY as shown in the example below. DO NOT deviate from this format.
Analyze the reviews and extract insights with customer quotes.

YOUR RESPONSE MUST USE MARKDOWN FORMATTING WITH PROPER LINE BREAKS.
IMPORTANT: PUT BLANK LINES BETWEEN EVERY ELEMENT (quotes, context, headers, separators).

CRITICAL FORMATTING REQUIREMENTS - YOU MUST FOLLOW THESE EXACTLY:

1. Start each main section with a numbered header like this:
## 1. Product Quality Issues

2. For each insight within a section, use this EXACT format:

### Subcategory Name (X mentions)

"First customer quote here"

"Second customer quote here"

*Context: Explanation of the pattern or insight in italics.*

---

3. IMPORTANT RULES:
- Use ## for main sections (with numbers)
- Use ### for subcategories (no brackets)
- Put EACH quote on its OWN line
- Put context in *italics* on its own line
- Add --- after each subcategory
- Leave blank lines between elements
- NO BULLET POINTS ANYWHERE

EXAMPLE OF CORRECT FORMAT:

## 1. Product Quality Issues

### Packaging Problems (3 mentions)

"The seal was broken, some honey leaked out."

"Box looked like it's been stepped on."

*Context: Multiple customers reported packaging damage during shipping.*

---

### Safety Concerns (1 mention)

"The safety seal was broken when it arrived."

*Context: Customer expressed concern about product tampering.*

---

Now analyze the reviews following this EXACT format.

Reviews to analyze:
{reviews_text}
"""
    
    log_debug(f"Preparing batch analysis with {len(reviews_text.split('Rating:')) - 1} reviews")
    response = call_openai_api(api_key, prompt, model)
    
    # Post-process to ensure proper formatting
    if response:
        # First, ensure all quotes are on separate lines
        # Look for quote patterns and add line breaks
        import re
        
        # Add line breaks before section headers
        response = re.sub(r'(?<!^)(?<![\n])## ', '\n\n## ', response)
        response = re.sub(r'(?<!^)(?<![\n])### ', '\n\n### ', response)
        
        # Ensure quotes are on separate lines - look for quote endings followed by quote beginnings
        response = re.sub(r'"\s*"', '"\n\n"', response)
        
        # Ensure Context is on its own line with proper formatting
        response = re.sub(r'"\s*Context:', '"\n\n*Context:', response)
        response = re.sub(r'"\s*\*Context:', '"\n\n*Context:', response)
        response = re.sub(r'\."\s*Context:', '."\n\n*Context:', response)
        
        # Ensure --- separators are on their own lines
        response = re.sub(r'(?<![\n])---', '\n\n---', response)
        response = re.sub(r'---(?![\n])', '---\n\n', response)
        
        # Fix any Context that might be running together with text
        response = re.sub(r'([.!?])\s*\*Context:', r'\1\n\n*Context:', response)
        
        # Ensure proper spacing after Context lines before next section
        response = re.sub(r'(\*Context:.*?\.)(?=\s*###)', r'\1\n\n---\n\n', response)
        
        # Clean up excessive newlines (more than 3 in a row)
        response = re.sub(r'\n{4,}', '\n\n\n', response)
        
        # Ensure the response starts clean
        response = response.strip()
    
    return response

def process_excel_files(api_key, instructions, excel_files, model="gpt-4o"):
    """Process all Excel files and extract insights"""
    
    log_debug(f"Starting analysis of {len(excel_files)} files with model {model}")
    
    all_insights = []
    
    # First, count total reviews across all files
    total_reviews = 0
    all_reviews_data = []
    
    status_text = st.empty()
    status_text.text("📊 Counting total reviews...")
    
    for file_name, file_content in excel_files.items():
        try:
            df = pd.read_excel(file_content)
            valid_reviews = df[df['Content'].notna()]
            count = len(valid_reviews)
            total_reviews += count
            all_reviews_data.append((file_name, valid_reviews))
            log_debug(f"Found {count} valid reviews in {file_name}")
        except Exception as e:
            error_msg = f"Error reading {file_name}: {str(e)}"
            log_debug(error_msg, "ERROR")
            st.error(error_msg)
            continue
    
    if total_reviews == 0:
        log_debug("No valid reviews found in any files", "WARNING")
        st.error("No valid reviews found in the uploaded files.")
        return [], 0
    
    # Now process all reviews with detailed progress
    progress_bar = st.progress(0)
    reviews_processed = 0
    batch_size = 10  # Reduced for better reliability
    
    status_text.text(f"🔍 Found {total_reviews} reviews to analyze...")
    time.sleep(1)
    
    # Time tracking for ETA
    start_time = time.time()
    
    for file_name, valid_reviews in all_reviews_data:
        file_insights = []
        
        for i in range(0, len(valid_reviews), batch_size):
            batch = valid_reviews.iloc[i:i+batch_size]
            batch_start = reviews_processed + 1
            batch_end = reviews_processed + len(batch)
            
            # Calculate ETA
            if reviews_processed > 0:
                elapsed = time.time() - start_time
                avg_time_per_review = elapsed / reviews_processed
                remaining_reviews = total_reviews - reviews_processed
                eta_seconds = remaining_reviews * avg_time_per_review
                eta_text = f" | ETA: {int(eta_seconds//60)}m {int(eta_seconds%60)}s"
            else:
                eta_text = ""
            
            # Update status with ETA
            status_text.text(f"🤖 Analyzing reviews {batch_start}-{batch_end} of {total_reviews} (from {file_name}){eta_text}")
            
            # Prepare reviews text
            reviews_text = ""
            for _, row in batch.iterrows():
                reviews_text += f"\n[Rating: {row['Rating']} stars]\n"
                if pd.notna(row.get('Title')):
                    reviews_text += f"Title: {row['Title']}\n"
                reviews_text += f"{row['Content'][:500]}...\n" if len(row['Content']) > 500 else f"{row['Content']}\n"
                reviews_text += "-" * 40 + "\n"
            
            # Check if analysis should be stopped
            if st.session_state.stop_analysis:
                log_debug("Analysis stopped by user", "WARNING")
                status_text.text("⚠️ Analysis stopped by user")
                return all_insights, reviews_processed
            
            # Get insights from GPT-4
            try:
                log_debug(f"Processing batch {batch_start}-{batch_end} from {file_name}")
                insights_text = extract_insights_from_batch(api_key, instructions, reviews_text, model)
                
                if insights_text:
                    file_insights.append({
                        'file': file_name,
                        'batch': f"{i+1}-{min(i+batch_size, len(valid_reviews))}",
                        'insights': insights_text
                    })
                    log_debug(f"Successfully extracted insights from batch {batch_start}-{batch_end}")
                else:
                    log_debug(f"No insights returned for batch {batch_start}-{batch_end}", "WARNING")
                
                # Update progress
                reviews_processed += len(batch)
                progress_bar.progress(reviews_processed / total_reviews)
                
                # Rate limiting (OpenAI is more lenient)
                time.sleep(0.5)
                
            except Exception as e:
                error_msg = f"Error analyzing batch {batch_start}-{batch_end}: {str(e)}"
                log_debug(f"{error_msg}\n{traceback.format_exc()}", "ERROR")
                st.error(error_msg)
                continue
        
        all_insights.extend(file_insights)
    
    status_text.text("✅ Analysis complete! Generating report...")
    
    return all_insights, total_reviews

def generate_consolidated_report(insights_data, total_reviews):
    """Generate a consolidated report from all insights"""
    
    report = [
        "# Customer Review Analysis Report",
        f"\n*Generated on {datetime.now().strftime('%Y-%m-%d %H:%M')}*",
        f"\n**Total Reviews Analyzed**: {total_reviews}",
        "\n---\n"
    ]
    
    # Consolidate all insights by category
    consolidated_insights = defaultdict(list)
    
    for batch in insights_data:
        insights_text = batch['insights']
        
        # Parse insights by section (assuming GPT-4 returns structured sections)
        current_category = None
        current_insights = []
        
        for line in insights_text.split('\n'):
            line = line.strip()
            
            # Check if this is a category header
            if line.startswith('##') or line.startswith('**') and ':' in line:
                # Save previous category's insights
                if current_category and current_insights:
                    consolidated_insights[current_category].extend(current_insights)
                
                # Start new category
                current_category = line.replace('##', '').replace('**', '').replace(':', '').strip()
                current_insights = []
            
            # Collect insight lines (bullets, quotes, etc.)
            elif line and (line.startswith('-') or line.startswith('•') or line.startswith('"') or line.startswith('*')):
                current_insights.append(line)
        
        # Don't forget the last category
        if current_category and current_insights:
            consolidated_insights[current_category].extend(current_insights)
    
    # Define category order and proper names
    category_order = [
        ('Product Quality Issues', ['quality', 'defect', 'problem', 'issue', 'crystalliz', 'leak', 'broken']),
        ('Health Benefits & Use Cases', ['benefit', 'health', 'helps', 'relief', 'healing', 'cure', 'treatment']),
        ('Value & Pricing', ['price', 'expensive', 'worth', 'value', 'cost', 'money', 'cheap']),
        ('Sensory Experience', ['taste', 'texture', 'smell', 'flavor', 'consistency', 'thick', 'runny']),
        ('Packaging & Delivery', ['shipping', 'package', 'delivery', 'arrived', 'seal', 'container']),
        ('Authenticity Concerns', ['authentic', 'fake', 'real', 'genuine', 'counterfeit']),
        ('Unexpected Discoveries', ['surprise', 'unexpected', 'didn\'t expect', 'amazed']),
        ('Customer Service', ['service', 'support', 'response', 'company']),
        ('Comparison to Competitors', ['compare', 'versus', 'better than', 'worse than']),
    ]
    
    # Write consolidated insights by category
    for category_name, keywords in category_order:
        # Find matching insights
        category_insights = []
        
        # Check consolidated insights first
        for key, insights in consolidated_insights.items():
            if any(keyword in key.lower() for keyword in keywords):
                category_insights.extend(insights)
        
        # Also check raw insights for this category
        for batch in insights_data:
            if any(keyword in batch['insights'].lower() for keyword in keywords):
                # Extract relevant lines
                for line in batch['insights'].split('\n'):
                    line = line.strip()
                    if line and (line.startswith('-') or line.startswith('•') or line.startswith('"')):
                        if any(keyword in line.lower() for keyword in keywords):
                            category_insights.append(line)
        
        # Deduplicate insights while preserving all unique quotes
        if category_insights:
            report.append(f"\n## {category_name}\n")
            
            seen_insights = set()
            unique_insights = []
            
            for insight in category_insights:
                # Normalize for comparison (remove bullet markers)
                normalized = insight.lstrip('-•* ').strip()
                
                # Check if we've seen this exact insight
                if normalized not in seen_insights:
                    seen_insights.add(normalized)
                    unique_insights.append(insight)
            
            # Add all unique insights (no limit)
            for insight in unique_insights:
                report.append(insight)
            
            report.append("")  # Add spacing between categories
    
    # Add any uncategorized insights
    uncategorized_insights = []
    all_keywords = [kw for _, keywords in category_order for kw in keywords]
    
    for batch in insights_data:
        if not any(keyword in batch['insights'].lower() for keyword in all_keywords):
            for line in batch['insights'].split('\n'):
                line = line.strip()
                if line and (line.startswith('-') or line.startswith('•') or line.startswith('"')):
                    uncategorized_insights.append(line)
    
    if uncategorized_insights:
        report.append("\n## Other Insights\n")
        seen = set()
        for insight in uncategorized_insights:
            normalized = insight.lstrip('-•* ').strip()
            if normalized not in seen:
                seen.add(normalized)
                report.append(insight)
    
    return '\n'.join(report)

# Main UI
st.title("🍯 Customer Review Analyzer (GPT-4)")
st.markdown("Extract insights and customer quotes from product reviews using OpenAI GPT-4")

# Sidebar
with st.sidebar:
    st.header("Configuration")
    
    # API Key
    api_key = st.text_input(
        "OpenAI API Key",
        type="password",
        help="Enter your OpenAI API key from platform.openai.com"
    )
    
    # Model selection
    model = st.selectbox(
        "Select Model",
        ["gpt-4o-mini", "gpt-4o", "gpt-4-turbo", "gpt-3.5-turbo"],
        help="GPT-4o-mini offers the best balance of quality and speed"
    )
    
    # Test API connection
    if api_key and st.button("Test API Connection"):
        with st.spinner("Testing..."):
            test_response = call_openai_api(api_key, "Hello, please respond with 'API working!'", model, max_tokens=50)
            if test_response:
                st.success("✅ API connection successful!")
                st.info(f"Response: {test_response}")
            else:
                st.error("❌ API connection failed")
    
    # Instructions
    st.subheader("Analysis Instructions")
    
    default_instructions = """# System Prompt: Comprehensive Product Review Analysis

You are a meticulous product review analyst. Your task is to analyze customer reviews with extreme thoroughness, extracting and documenting EVERY insight, issue, benefit, and detail mentioned. You must operate as if you're highlighting key phrases in different colors, but instead you'll organize them into a comprehensive report.

## Your Core Directive
**DO NOT SUMMARIZE. DOCUMENT EVERYTHING.** Your goal is to create a report so detailed that someone reading it would have the same knowledge as if they had personally read every single review.

## Categories to Identify and Extract

### 1. Product Issues & Defects
- Physical damage or defects in the product
- Packaging problems (broken seals, leaking, inadequate protection)
- Missing parts, components, or accessories
- Quality inconsistencies between orders
- Product degradation or expiration issues
- Malfunction or failure to work as intended
- Safety concerns or hazards mentioned
- Size/fit discrepancies from description
- Material quality issues (cheap, flimsy, different than advertised)
- Design flaws or usability problems
- Batch-to-batch variations
- Manufacturing defects or errors

### 2. Use Cases & Benefits
- Primary intended use described
- Alternative/creative uses discovered
- Specific problems it solved or didn't solve
- Effectiveness for stated purpose
- Side effects or unexpected results (positive or negative)
- Learning curve or ease of use
- Frequency and duration of use mentioned
- Combined use with other products
- Seasonal or situational uses
- Professional vs personal use cases
- Benefits for specific demographics or conditions
- Performance in different environments or contexts

### 3. Value Assessments
- Direct price comments (expensive, cheap, fair)
- Value for money judgments
- Quantity vs price evaluations
- Comparisons to competitor pricing
- Repeat purchase intentions stated
- Cost per use calculations
- Hidden costs mentioned (accessories, maintenance)
- Bulk buying considerations
- Sales/discount experiences
- Subscription or auto-delivery feedback
- Long-term value assessments
- Worth it vs not worth it conclusions

### 4. Authenticity & Trust Signals
- Counterfeit or fake product concerns
- Verification methods attempted
- Seller credibility mentions
- Brand authenticity markers discussed
- Comparison to previous authentic purchases
- Certificate or proof of authenticity references
- Suspicious packaging or labeling
- Different than official product descriptions
- Third-party seller concerns
- Gray market or unauthorized dealer mentions
- Batch codes or serial number issues
- Trust in platform/marketplace comments

### 5. Experience Descriptors
- Sensory descriptions (taste, smell, texture, appearance, sound)
- First impressions upon opening/receiving
- Changes in experience over time
- Emotional responses (disappointment, delight, frustration)
- Ease or difficulty of use
- Performance in specific conditions
- Speed of results or effectiveness
- Comparison to expectations set by marketing
- Physical sensations during/after use
- Aesthetic assessments
- Intuitive vs confusing aspects
- Overall satisfaction descriptors

### 6. Time-Related Observations
- Product lifespan or durability
- How quickly results were seen
- Degradation over time
- Frequency of replacement needed
- Shelf life experiences
- Long-term effectiveness changes
- Seasonal performance variations
- Break-in period required
- Time investment for use/maintenance
- Delivery and shipping timeframes
- How long customer has been using product/brand
- Changes in formula/design over time

### 7. Expectations vs Reality
- Comparison to product photos
- Marketing claims vs actual performance
- Size perception vs actual size
- Quality expectations not met or exceeded
- Feature disappointments or pleasant surprises
- Packaging presentation vs product quality
- Description accuracy issues
- Missing advertised features
- Better or worse than reviews suggested
- Comparison to in-store versions
- Online vs retail differences noted

### 8. Customer Service Interactions
- Return or refund experiences
- Seller responsiveness to issues
- Replacement product stories
- Warranty claims or denials
- Communication quality and speed
- Problem resolution satisfaction
- Policies that helped or hindered
- Language barriers mentioned
- Follow-up service experiences
- Technical support interactions
- Complaint handling descriptions
- Proactive seller outreach mentioned

### 9. User Context
- Who is using the product (age, gender, specific needs)
- Gift-giving experiences
- Household members' different reactions
- Pet-related usage
- Professional vs hobbyist use
- Health conditions affecting use
- Geographic location impacts
- Living situation relevance
- Experience level with product category
- Cultural or dietary considerations
- Accessibility for disabled users
- Special circumstances of use

### 10. Recommendations & Warnings
- Direct buy/don't buy advice
- Specific user groups who should/shouldn't buy
- Safety warnings or precautions
- Tips for best results
- What to watch out for
- Alternative product suggestions
- Proper usage instructions lacking in manual
- Common mistakes to avoid
- Storage or maintenance advice
- Who would most benefit
- Situations where product excels/fails
- Critical information company should disclose

### 11. Unexpected Discoveries
- Unintended uses that worked well
- Surprising benefits not advertised
- Unexpected incompatibilities
- Hidden features discovered
- Unmentioned requirements or needs
- Surprising reactions or allergies
- Unexpected costs after purchase
- Additional items needed for proper use
- Environmental impacts noticed
- Multi-purpose applications found
- Interactions with other products/medications
- Secondary benefits or drawbacks

## Critical Instructions

1. **Include exact quotes** - Always use the customer's exact words
2. **Document everything** - Even if mentioned only once
3. **Maintain context** - Show what prompted each comment
4. **Track patterns** - Note when multiple reviews mention similar things
5. **Preserve nuance** - Don't simplify complex customer experiences

For each finding, use this format:

### Specific Issue/Benefit/Finding (X mentions)

"First exact quote from customer"

"Another exact quote from customer"

*Context: Brief explanation of when this is relevant or what pattern this represents.*

---

IMPORTANT FORMATTING RULES - FOLLOW EXACTLY:
1. Number main sections like: ## 1. Product Issues & Defects
2. Use ### for subcategory headings like: ### Packaging Problems (5 mentions)
3. Put each quote on its own line with blank lines between
4. Use *italics* for context on its own line
5. Add --- after each subcategory section
6. Leave blank lines between ALL elements
7. Do NOT use bullet points anywhere
8. Follow the example format shown above EXACTLY

Remember: Your report should be so comprehensive that it serves as a complete substitute for reading all reviews manually. Every insight, no matter how minor, must be captured and documented."""
    
    instructions = st.text_area(
        "Instructions for analysis:",
        value=default_instructions,
        height=600,
        help="These comprehensive instructions ensure all insights and quotes are captured"
    )

# Main content
col1, col2 = st.columns([2, 1])

with col1:
    st.header("Upload Review Files")
    
    uploaded_files = st.file_uploader(
        "Select Excel files with reviews",
        type=['xlsx', 'xls'],
        accept_multiple_files=True,
        help="Files should contain: Content, Rating, and optionally Title columns"
    )
    
    if uploaded_files:
        st.success(f"✅ {len(uploaded_files)} files uploaded")
        
        # Show file info
        with st.expander("View uploaded files"):
            for file in uploaded_files:
                try:
                    df_preview = pd.read_excel(file)
                    review_count = len(df_preview[df_preview['Content'].notna()])
                    st.write(f"**{file.name}**")
                    st.write(f"- Total rows: {len(df_preview)}")
                    st.write(f"- Valid reviews: {review_count}")
                    st.write(f"- Average rating: {df_preview['Rating'].mean():.2f}")
                    
                    # Show rating distribution
                    rating_dist = df_preview['Rating'].value_counts().sort_index()
                    st.write("- Rating distribution:")
                    for rating, count in rating_dist.items():
                        st.write(f"  - {rating}★: {count} reviews")
                        
                except Exception as e:
                    st.write(f"**{file.name}** - Error reading file: {str(e)}")
    
    # Show analysis progress right after file info if analysis is running
    if st.session_state.analysis_in_progress:
        st.markdown("---")
        st.markdown("### 🔄 Analysis Progress")
        progress_placeholder = st.empty()
        spinner_placeholder = st.empty()

with col2:
    st.header("Analysis Status")
    
    ready = all([api_key, instructions, uploaded_files])
    
    if st.session_state.analysis_in_progress:
        st.warning("🔄 Analysis in progress...")
        st.error("⚠️ To stop the analysis, refresh the page (Cmd/Ctrl + R)")
        st.caption("Note: Current batch will complete before stopping")
    elif ready:
        st.success("✅ Ready to analyze")
        
        # Show estimated cost
        total_reviews = 0
        for file in uploaded_files:
            try:
                df = pd.read_excel(file)
                total_reviews += len(df[df['Content'].notna()])
            except:
                pass
        
        if total_reviews > 0:
            # Rough estimate: ~500 tokens per review batch
            estimated_tokens = (total_reviews / 10) * 2500  # 500 tokens prompt + 2000 response
            if model == "gpt-4o":
                estimated_cost = (estimated_tokens / 1000) * 0.01  # ~$0.01 per 1K tokens
            else:
                estimated_cost = (estimated_tokens / 1000) * 0.002
            
            # Calculate estimated time
            estimated_time = total_reviews * 0.6  # ~0.6 seconds per review with smaller batches
            
            st.info(f"📊 Total reviews to analyze: **{total_reviews:,}**")
            st.info(f"💰 Estimated cost: **~${estimated_cost:.2f}**")
            st.info(f"⏱️ Estimated time: **~{int(estimated_time//60)}m {int(estimated_time%60)}s**")
        
        # Show clear stop instructions FIRST if analysis is in progress
        if st.session_state.analysis_in_progress:
            st.error("🛑 **TO STOP THE ANALYSIS:**")
            col1, col2 = st.columns(2)
            with col1:
                st.info("**Option 1:** Press Ctrl+C in your terminal")
            with col2:
                st.info("**Option 2:** Refresh this page (Cmd/Ctrl + R)")
            st.caption("The current API call will complete before stopping.")
        
        # Single start button
        start_button = st.button(
            "🚀 Start Analysis", 
            type="primary", 
            use_container_width=True,
            disabled=st.session_state.analysis_in_progress
        )
            
        if start_button and not st.session_state.analysis_in_progress:
            # Reset flags
            st.session_state.stop_analysis = False
            st.session_state.analysis_in_progress = True
            
            # Clear previous debug logs
            st.session_state.debug_logs = []
            log_debug("Starting new analysis session")
            
            # Don't rerun - continue with analysis below
        
        # Run analysis if the flag is set
        if st.session_state.analysis_in_progress and not st.session_state.stop_analysis:
            # Prepare files
            excel_files = {file.name: file for file in uploaded_files}
            
            # Process reviews
            start_time = time.time()
            
            # Process reviews (spinner will show in the placeholder above)
            try:
                # The progress is shown in the placeholders we created above
                insights_data, total_reviews = process_excel_files(
                    api_key, instructions, excel_files, model
                )
                
                # Check if analysis was stopped
                if st.session_state.stop_analysis:
                    st.warning("⚠️ Analysis was stopped. Partial results may be available.")
                    if insights_data:
                        # Still generate report with partial data
                        log_debug("Generating report with partial data")
                        report = generate_consolidated_report(insights_data, total_reviews)
                        st.session_state.report_content = report
                        st.session_state.analysis_complete = True
                elif insights_data:
                    # Generate report
                    log_debug("Generating consolidated report")
                    report = generate_consolidated_report(insights_data, total_reviews)
                    
                    st.session_state.report_content = report
                    st.session_state.analysis_complete = True
                    
                    elapsed_time = time.time() - start_time
                    log_debug(f"Analysis completed in {elapsed_time:.1f} seconds")
                    
                    st.success(f"✅ Analysis complete!")
                    st.balloons()
                    
                    # Show analysis summary metrics
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.metric("Total Reviews", f"{total_reviews:,}")
                    with col2:
                        st.metric("Processing Time", f"{elapsed_time:.1f}s")
                    with col3:
                        st.metric("Avg Time/Review", f"{elapsed_time/total_reviews:.2f}s")
                else:
                    log_debug("No insights were extracted from the analysis", "ERROR")
                    st.error("No insights were extracted. Please check your API key and try again.")
            
            except KeyboardInterrupt:
                log_debug("Analysis interrupted by user (Ctrl+C)", "WARNING")
                st.warning("⚠️ Analysis interrupted by user.")
                st.session_state.analysis_in_progress = False
                st.session_state.stop_analysis = True
                
            except Exception as e:
                error_msg = f"Analysis failed: {str(e)}"
                log_debug(f"{error_msg}\n{traceback.format_exc()}", "ERROR")
                st.error(error_msg)
            finally:
                # Reset the flag
                st.session_state.analysis_in_progress = False
    
    else:
        missing = []
        if not api_key:
            missing.append("API Key")
        if not instructions:
            missing.append("Instructions")
        if not uploaded_files:
            missing.append("Excel files")
        
        st.warning(f"Missing: {', '.join(missing)}")

# Results section
if st.session_state.analysis_complete and st.session_state.report_content:
    st.header("📊 Analysis Results")
    
    # Display report
    with st.container():
        # Parse the markdown content and display as clean formatted text
        lines = st.session_state.report_content.split('\n')
        
        # Style for the report with boxes
        st.markdown("""
        <style>
        .report-title { font-size: 28px; font-weight: bold; margin-bottom: 10px; color: #1f2937; }
        .report-meta { font-style: italic; margin-bottom: 5px; color: #6b7280; }
        .report-stats { font-weight: bold; margin-bottom: 20px; color: #1f2937; }
        .section-header { font-size: 22px; font-weight: bold; margin-top: 30px; margin-bottom: 20px; color: #1f2937; }
        .insight-box {
            border: 1px solid #e5e7eb;
            border-radius: 8px;
            padding: 16px;
            margin: 16px 0;
            background-color: #f9fafb;
        }
        .subsection-header { 
            font-size: 18px; 
            font-weight: bold; 
            margin-bottom: 12px; 
            color: #374151;
        }
        .quote { 
            margin: 8px 0;
            padding-left: 16px;
            border-left: 3px solid #3b82f6;
            color: #1f2937;
            line-height: 1.6;
        }
        .context { 
            font-style: italic; 
            margin-top: 12px;
            padding: 10px;
            background-color: #eff6ff;
            border-radius: 4px;
            color: #1e40af;
        }
        </style>
        """, unsafe_allow_html=True)
        
        # Helper function to display insight box
        def display_insight_box(title, quotes, context):
            html = f'<div class="insight-box">'
            html += f'<div class="subsection-header">{title}</div>'
            for quote in quotes:
                html += f'<div class="quote">{quote}</div>'
            if context:
                html += f'<div class="context">{context}</div>'
            html += '</div>'
            st.markdown(html, unsafe_allow_html=True)
        
        # Process content into structured format
        current_section = None
        current_subsection = None
        current_quotes = []
        current_context = None
        
        for i, line in enumerate(lines):
            line = line.strip()
            next_line = lines[i+1].strip() if i+1 < len(lines) else ""
            
            if line.startswith('# '):
                # Main title
                st.markdown(f'<div class="report-title">{line[2:]}</div>', unsafe_allow_html=True)
            
            elif line.startswith('*Generated on'):
                # Meta info
                st.markdown(f'<div class="report-meta">{line[1:-1]}</div>', unsafe_allow_html=True)
            
            elif line.startswith('**Total Reviews'):
                # Stats
                st.markdown(f'<div class="report-stats">{line[2:-2]}</div>', unsafe_allow_html=True)
            
            elif line.startswith('## '):
                # Section headers
                current_section = line[3:]
                st.markdown(f'<div class="section-header">{current_section}</div>', unsafe_allow_html=True)
            
            elif line.startswith('### '):
                # Before starting a new subsection, display any pending content
                if current_subsection and (current_quotes or current_context):
                    display_insight_box(current_subsection, current_quotes, current_context)
                
                # Start new subsection
                current_subsection = line[4:]
                current_quotes = []
                current_context = None
            
            elif line.startswith('"') and line.endswith('"'):
                # Collect quotes
                current_quotes.append(line)
            
            elif line.startswith('*Context:') or line.startswith('Context:'):
                # Store context
                current_context = line.replace('*Context:', 'Context:').replace('*', '')
            
            elif line == '---' or (i == len(lines) - 1 and current_subsection):
                # End of subsection or end of content
                if current_subsection and (current_quotes or current_context):
                    display_insight_box(current_subsection, current_quotes, current_context)
                    current_subsection = None
                    current_quotes = []
                    current_context = None
    
    # Simple copy section
    st.markdown("---")
    
    # Create a clean text version for copying
    clean_text = st.session_state.report_content
    # Remove markdown formatting
    clean_text = clean_text.replace('## ', '').replace('### ', '').replace('*', '').replace('---', '\n—————\n')
    
    # Copy button and text area
    col1, col2 = st.columns([1, 4])
    
    with col1:
        st.markdown("### 📋 Copy Report")
        if st.button("📋 Click to Copy All", use_container_width=True):
            st.info("✅ Select all text below (Ctrl/Cmd + A) then copy (Ctrl/Cmd + C)")
    
    with col2:
        st.text_area(
            "Full Report (Select All & Copy)",
            value=clean_text,
            height=400,
            disabled=False,
            label_visibility="collapsed"
        )
    
    # Download options
    st.markdown("### 💾 Download Options")
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.download_button(
            label="📥 Download as Text",
            data=clean_text,
            file_name=f"review_analysis_{datetime.now().strftime('%Y%m%d_%H%M')}.txt",
            mime="text/plain"
        )
    
    with col2:
        st.download_button(
            label="📥 Download as Markdown",
            data=st.session_state.report_content,
            file_name=f"review_analysis_{datetime.now().strftime('%Y%m%d_%H%M')}.md",
            mime="text/markdown"
        )
    
    with col3:
        # Create summary
        summary = f"REVIEW ANALYSIS SUMMARY\n\nDate: {datetime.now().strftime('%Y-%m-%d')}\nTotal Reviews Analyzed: {st.session_state.report_content.count('mentions)')}\n\nKEY INSIGHTS:\n{clean_text[:1000]}..."
        st.download_button(
            label="📥 Download Summary",
            data=summary,
            file_name=f"review_summary_{datetime.now().strftime('%Y%m%d_%H%M')}.txt",
            mime="text/plain"
        )

# Help section
with st.expander("ℹ️ Help & Instructions"):
    st.markdown("""
    ### How to use this app:
    
    1. **Get an OpenAI API Key**: 
       - Go to [platform.openai.com](https://platform.openai.com)
       - Create an account and generate an API key
       - Add credits to your account
    
    2. **Prepare Your Data**:
       - Excel files must have these columns:
         - `Content`: The review text
         - `Rating`: Star rating (1-5)
         - `Title` (optional): Review title
    
    3. **Choose Your Model**:
       - **GPT-4o**: Best quality, recommended for important analyses
       - **GPT-4o-mini**: Good balance of quality and cost
       - **GPT-3.5-turbo**: Fastest and cheapest, still good quality
    
    4. **Customize Instructions**:
       - Modify the analysis instructions to focus on what matters to you
       - Be specific about what insights you want to extract
    
    5. **Run Analysis**:
       - Upload your Excel files
       - Click "Start Analysis"
       - Wait for processing (typically 20-60 seconds per 100 reviews)
    
    6. **Download Results**:
       - Review the insights in the app
       - Download as Markdown for documentation
       - Download as Text for easy sharing
       - Download Summary for quick overview
    
    ### Cost Estimates:
    - GPT-4o: ~$0.01 per 100 reviews
    - GPT-4o-mini: ~$0.002 per 100 reviews
    - GPT-3.5-turbo: ~$0.001 per 100 reviews
    
    ### Tips:
    - The app processes reviews in batches of 10 for better reliability
    - ALL valuable customer quotes are extracted (no limits on quantity)
    - Insights are consolidated across all products into unified categories
    - Duplicate insights are filtered out automatically
    - The final report combines insights from all uploaded files
    """)

# Debug logs section
if st.session_state.debug_logs:
    with st.expander("🔧 Debug Logs (Click to expand)", expanded=False):
        st.markdown("### API Call Logs")
        st.markdown("*These logs show all OpenAI API interactions and processing steps*")
        
        # Add a refresh button
        col1, col2 = st.columns([1, 4])
        with col1:
            if st.button("🔄 Refresh Logs"):
                st.rerun()
        
        # Display logs in a scrollable container
        log_container = st.container()
        with log_container:
            # Create a text area with all logs
            logs_text = "\n".join(st.session_state.debug_logs)
            st.text_area(
                "Debug Output:",
                value=logs_text,
                height=400,
                disabled=True,
                help="Shows all API calls, responses, errors, and processing steps"
            )
            
        # Summary statistics
        st.markdown("### Log Summary")
        total_logs = len(st.session_state.debug_logs)
        error_logs = len([log for log in st.session_state.debug_logs if "[ERROR]" in log])
        warning_logs = len([log for log in st.session_state.debug_logs if "[WARNING]" in log])
        
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Total Entries", total_logs)
        with col2:
            st.metric("Errors", error_logs, delta_color="inverse")
        with col3:
            st.metric("Warnings", warning_logs, delta_color="inverse")
            
        # Download logs button
        st.download_button(
            label="📥 Download Full Logs",
            data=logs_text,
            file_name=f"debug_logs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
            mime="text/plain"
        )

st.markdown("---")
st.markdown("Built with Streamlit | Powered by OpenAI GPT-4")
import streamlit as st
import ollama
from pydantic import BaseModel, Field
from typing import List, Literal
from pypdf import PdfReader

# 1. Define the exact JSON structure we want the LLM to return
class RiskAssessment(BaseModel):
    category: str = Field(description="The legal area (e.g., Non-Compete, Intellectual Property, Termination, Working Hours)")
    clause_text: str = Field(description="The exact quote or snippet from the contract being flagged.")
    risk_level: Literal["Red", "Yellow", "Green"] = Field(description="Red for dangerous/predatory, Yellow for concerning/unclear, Green for employee-friendly or standard.")
    explanation: str = Field(description="Why this specific clause was flagged with this risk level.")
    remediation: str = Field(description="Actionable advice on how the employee should ask to rewrite this clause.")

class ContractAuditReport(BaseModel):
    findings: List[RiskAssessment]

# 2. Helper function to extract text from an uploaded PDF
def extract_text_from_pdf(uploaded_file):
    reader = PdfReader(uploaded_file)
    text = ""
    for page in reader.pages:
        text += page.extract_text() + "\n"
    return text

# 3. Streamlit UI Setup
st.set_page_config(page_title="AI Contract Auditor", layout="wide")
st.title("🛡️ Private Employment Contract Auditor")
st.subheader("Upload your contract to scan for hidden risks and unfair clauses.")

uploaded_file = st.file_uploader("Upload Employment Contract (PDF)", type=["pdf"])

if uploaded_file is not None:
    with st.spinner("Extracting text and running local AI audit... (This may take a minute)"):
        # Extract contract text
        contract_text = extract_text_from_pdf(uploaded_file)
        
        # Craft the evaluation prompt
        system_prompt = (
            "You are an expert employment lawyer auditing a contract from the perspective of protecting the employee. "
            "Analyze the provided contract text. Identify key clauses regarding Non-Competes, IP Ownership, "
            "Termination/Notice Periods, and Compensation/Overtime. For each finding, assign a risk_level:\n"
            "- 'Red': Highly restrictive, potentially illegal, or predatory clauses.\n"
            "- 'Yellow': Vague clauses that could cause problems, or heavily favor the employer.\n"
            "- 'Green': Standard, balanced, or highly favorable clauses for the worker.\n\n"
            "You must strictly output your response matching the requested JSON schema."
        )
        
        # Call the local model using Ollama's structured output mode
        # Works perfectly with models like gemma2, llama3, or mistral
        response = ollama.chat(
            model='llama3.2:3b', # Ensure you have run `ollama run gemma2` in your terminal
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Here is the contract text to audit:\n\n{contract_text}"}
            ],
            # Enforce the Pydantic schema structure
            format=ContractAuditReport.model_json_schema()
        )
        
        # Parse the structured JSON response
        try:
            audit_data = ContractAuditReport.model_validate_json(response['message']['content'])
            
            st.success("Audit Complete!")
            st.divider()
            
            # 4. Render the colored dashboard based on the risk levels
            for finding in audit_data.findings:
                # Assign UI colors based on risk levels
                if finding.risk_level == "Red":
                    color_accent = "🔴 HIGH RISK"
                    box_css = "error"
                elif finding.risk_level == "Yellow":
                    color_accent = "🟡 MEDIUM RISK"
                    box_css = "warning"
                else:
                    color_accent = "🟢 LOW RISK / SAFE"
                    box_css = "info"
                
                # Display individual findings inside clean expandable cards
                with st.expander(f"{color_accent} | {finding.category}"):
                    st.markdown(f"**Flagged Text:** *\"{finding.clause_text}\"*")
                    
                    if finding.risk_level == "Red":
                        st.error(f"**Why it's a risk:** {finding.explanation}")
                    elif finding.risk_level == "Yellow":
                        st.warning(f"**Why it's a risk:** {finding.explanation}")
                    else:
                        st.info(f"**Analysis:** {finding.explanation}")
                        
                    st.markdown(f"💡 **How to negotiate this:** {finding.remediation}")
                    
        except Exception as e:
            st.error("Failed to parse the model output. Try running the document again or verify your local model version.")
            st.write(response['message']['content'])
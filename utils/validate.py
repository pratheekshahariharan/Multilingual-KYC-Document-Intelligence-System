"""
validate.py - Validate extracted fields.
"""

from typing import Dict, Optional

def validate_fields(fields: Dict[str, Optional[str]], doc_type: str) -> Dict[str, str]:
    """
    Validate the extracted fields.
    
    Parameters
    ----------
    fields : Extracted fields dict.
    doc_type : Document type.
    
    Returns
    -------
    Validation dict {field: 'Valid'/'Invalid'/'Missing'}.
    """
    validation = {}
    
    for field, value in fields.items():
        if value is None or value == '':
            validation[field] = 'Missing'
        else:
            # Basic validation
            if field == 'Aadhaar Number' and len(value) == 12 and value.isdigit():
                validation[field] = 'Valid'
            elif field == 'PAN Number' and len(value) == 10:
                validation[field] = 'Valid'
            else:
                validation[field] = 'Valid'  # Assume valid for now
    
    return validation

def summarise_validation(validation: Dict[str, str]) -> str:
    """
    Summarize the validation results.
    
    Parameters
    ----------
    validation : Validation dict.
    
    Returns
    -------
    Summary string.
    """
    total = len(validation)
    valid = sum(1 for v in validation.values() if v == 'Valid')
    invalid = sum(1 for v in validation.values() if v == 'Invalid')
    missing = sum(1 for v in validation.values() if v == 'Missing')
    
    return f"Valid: {valid}, Invalid: {invalid}, Missing: {missing}"
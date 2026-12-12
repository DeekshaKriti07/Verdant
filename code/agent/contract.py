from .schemas import Schema

class QuotedOverride(Schema):
    field:str
    value:str
    quote:str
    source_id:str

class Contract(Schema):
    overrides:list[QuotedOverride]=[]
    needs_review:bool=True
    reader_status:str='disabled'


def verify_quote(quote,text):
    normalize=lambda s:' '.join(s.casefold().split())
    return bool(quote.strip()) and normalize(quote) in normalize(text)

def validate_contract(contract,sources):
    for override in contract.overrides:
        if override.source_id not in sources or not verify_quote(override.quote,sources[override.source_id]):
            raise ValueError('override lacks a verified source quote')
    return contract

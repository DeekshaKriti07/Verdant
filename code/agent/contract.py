from .schemas import Schema
from contribution_terms import read_contributions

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

def read_contract(request):
    if request['objective'] != 'net_value':
        return Contract()
    terms = read_contributions(request['question'], request['as_of'])
    return Contract(
        reader_status='quoted' if terms else 'unresolved',
        overrides=[
            QuotedOverride(field=f'net_contribution_per_unit.{ad_id}', value=str(amount),
                           quote=quote, source_id=request['case_id'])
            for ad_id, (amount, quote) in terms.items()
        ],
    )

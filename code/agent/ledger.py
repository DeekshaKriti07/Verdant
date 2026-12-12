from .schemas import Schema

class Recipe(Schema):
    ad_id:str
    scope_id:str
    deliveries:list[str]
    outcome_reports:list[str]
    secondary_reports:list[str]
    spend_usd:float
    outcomes:int|None
    numerator:int|None
    denominator:int|None
    formulas:dict[str,str]
    gaps:list[str]

class Ledger:
    def __init__(self):self.refs={};self.recipes=[];self.comparison_recipes={}
    def cite(self,source_id,detail):
        if source_id not in self.refs:self.refs[source_id]={'source_id':source_id,'detail':detail}
    def evidence(self):return list(self.refs.values())

"""Small validator for the deliberately restricted provider schema vocabulary."""
from fastapi import HTTPException

def validate_schema(value,schema):
    t=schema['type']
    valid={'string':lambda:isinstance(value,str),'boolean':lambda:isinstance(value,bool),'array':lambda:isinstance(value,list),'object':lambda:isinstance(value,dict)}[t]()
    if not valid:raise HTTPException(502,'AI 返回的数据结构无效，结果未保存。')
    if t=='object':
        if set(value)!=set(schema['required']):raise HTTPException(502,'AI 返回的数据结构不完整，结果未保存。')
        for k,v in value.items():validate_schema(v,schema['properties'][k])
    if t=='array':
        for v in value:validate_schema(v,schema['items'])

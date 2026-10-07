"""Small reviewable expression configuration, not descriptions of national habits.

Region controls spelling and one optional phrasing preference. Relationship and
formality control politeness; all entries remain appropriate in both regions.
"""
PROFILES={
    'US':{'spelling':{'generalising':'generalizing','summarise':'summarize'},'new_neutral_opening':'Could we'},
    'UK':{'spelling':{'generalizing':'generalising','summarize':'summarise'},'new_neutral_opening':'Shall we'},
}

def choose(simple,natural,region,level,formality,relationship,scene):
    phrase=simple if level in ['A2','B1'] else natural
    if formality=='formal' or relationship=='professor':phrase=natural
    if formality=='casual' and relationship=='familiar':phrase=simple
    if relationship=='new' and scene in ['clarification','kickoff']:phrase=natural
    for old,new in PROFILES[region]['spelling'].items():phrase=phrase.replace(old,new)
    if scene=='kickoff' and relationship=='new' and formality=='neutral':
        phrase=phrase.replace('Shall we',PROFILES[region]['new_neutral_opening']).replace('Could we',PROFILES[region]['new_neutral_opening'])
    return phrase

"""Opt-in synthetic acceptance; requires a real Gemini credential."""
import os
import json
from .rag import answer_question, Passage
from .providers import gemini_generator

def main():
    print('1/4 Loading AI libraries...', flush=True)
    from google import genai
    from sentence_transformers import SentenceTransformer
    print('2/4 Loading embedding model...', flush=True)
    model=SentenceTransformer("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
    client=genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    generate=gemini_generator(client,[os.environ["PKI_GEMINI_MODEL"]])
    texts=["O código de aprovação do projeto piloto é AZUL-731.",
           "A receita de bolo utiliza farinha e ovos."]
    vectors=model.encode(texts,normalize_embeddings=True)
    def retrieve(question,k):
        q=model.encode([question],normalize_embeddings=True)[0]
        scores=vectors @ q
        return sorted([Passage("synthetic-"+str(i),1,t,float(s))
                       for i,(t,s) in enumerate(zip(texts,scores))],
                      key=lambda p:p.score,reverse=True)[:k]
    question="Qual é o código de aprovação do projeto piloto?"
    ranked=retrieve(question,2)
    assert ranked[0].source=="synthetic-0", "Semantic ranking failed"
    print('3/4 Semantic ranking passed. Calling Gemini...', flush=True)
    result=answer_question(question,retrieve,generate,min_score=.5)
    assert result.status=="answered" and "AZUL-731" in result.text
    assert any(p.source=="synthetic-0" for p in result.sources)
    print('4/4 Gemini answer and citation passed. Checking abstention...', flush=True)
    unrelated=answer_question("Qual é a órbita de Netuno?",retrieve,generate,min_score=.5)
    assert unrelated.status=="insufficient", "Abstention failed"
    print(json.dumps({"status":"passed","relevant_scores":[p.score for p in ranked],
                      "unrelated_scores":[p.score for p in retrieve("Qual é a órbita de Netuno?",2)]}))

if __name__=="__main__":
    main()

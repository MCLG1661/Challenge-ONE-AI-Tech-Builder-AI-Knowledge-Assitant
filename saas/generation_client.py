"""Controlled answer generation; never enabled automatically."""
import re
try:
    from .auth_client import ApiError
    from .originals_client import OriginalsClient
except ImportError:
    from auth_client import ApiError
    from originals_client import OriginalsClient


def generation_config_issue(enabled,gate,key):
    if not enabled:
        return "disabled"
    if not isinstance(gate,str) or not re.fullmatch(r"[0-9a-f]{64}",gate):
        return "gate"
    if not isinstance(key,str) or not key.strip() or key.startswith("COLE_"):
        return "key"
    return None


class GenerationClient(OriginalsClient):
    def generation_reserve(self,token,aid,rid,gate,consent):
        r=self._rpc(token,"ka_generation_reserve",{"aid":aid,"rid":rid,"gate_secret":gate,"consent":consent})
        if not isinstance(r,dict) or not isinstance(r.get("question"),str) or not isinstance(r.get("chunks"),list):
            raise ApiError()
        return r

    def generation_finish(self,token,aid,rid,gate,answer,failed=False):
        if self._rpc(token,"ka_generation_finish",{"aid":aid,"rid":rid,"gate_secret":gate,
                                                   "answer_text":answer,"failed":failed}) is not True:
            raise ApiError()


def valid_reference_groups(answer, count):
    if not isinstance(answer,str) or not 1<=count<=5:
        return False
    found=False
    for group in re.findall(r"\[([^\[\]]*)\]",answer):
        if re.search(r"[0-9]",group):
            if not re.fullmatch(r"[1-5](?:\s*,\s*[1-5])*",group):
                return False
            if any(int(value.strip())>count for value in group.split(",")):
                return False
            found=True
    return found


def guarded_generate(client,token,aid,rid,gate,key,consent,generate,en=False):
    """No provider call until consent AND server-side atomic reservation."""
    if consent is not True or not isinstance(gate,str) or not re.fullmatch(r"[0-9a-f]{64}",gate) or not key:
        raise ApiError()
    permit=client.generation_reserve(token,aid,rid,gate,True)
    try:
        question=permit["question"]
        chunks=permit["chunks"]
        if not 1<=len(question)<=2000 or not 1<=len(chunks)<=5 or any(
            not isinstance(c,list) or len(c)!=5 or not isinstance(c[3],str) for c in chunks):
            raise ApiError()
        answer=generate(key,question,chunks,en)
        if not isinstance(answer,str) or not answer.strip() or len(answer.encode())>12000:
            raise ApiError()
        if not valid_reference_groups(answer,len(chunks)):
            raise ApiError()
        client.generation_finish(token,aid,rid,gate,answer)
        return answer
    except Exception:
        try:
            client.generation_finish(token,aid,rid,gate,None,failed=True)
        except Exception:
            pass
        raise ApiError() from None

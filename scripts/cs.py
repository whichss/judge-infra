"""CloudStack API 호출 도우미(조회·S1 장애 주입용). 키는 terraform.tfvars에서 읽고 출력하지 않는다.
사용: python3 scripts/cs.py terraform/10-cluster <command> key=value ...
"""
import re,sys,hmac,hashlib,base64,urllib.parse,urllib.request,json
d=sys.argv[1]
tv=open(d+'/terraform.tfvars').read(); vf=open(d+'/variables.tf').read()
def g(k,src):
    m=re.search(r'^\s*'+k+r'\s*=\s*"([^"]+)"',src,re.M); return m.group(1) if m else None
key=g('api_key',tv); sec=g('secret_key',tv)
url=g('api_url',tv) or re.search(r'variable "api_url".*?default\s*=\s*"([^"]+)"',vf,re.S).group(1)
p={'command':sys.argv[2],'response':'json','apikey':key}
for a in sys.argv[3:]:
    k,v=a.split('=',1); p[k]=v
q='&'.join(f"{k}={urllib.parse.quote(str(v),safe='*')}" for k,v in sorted(p.items()))
sig=base64.b64encode(hmac.new(sec.encode(),q.lower().encode(),hashlib.sha1).digest()).decode()
r=json.load(urllib.request.urlopen(url+'?'+q+'&signature='+urllib.parse.quote(sig,safe=''),timeout=20))
print(json.dumps(r))

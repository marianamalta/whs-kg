import os

import requests
from rdflib import Graph, Namespace

# Server and credentials come from the environment, never from the repository:
#   WHS_FUSEKI_URL   e.g. https://<host>   (Fuseki base URL)
#   WHS_FUSEKI_USER / WHS_FUSEKI_PASSWORD
SERVER = os.environ["WHS_FUSEKI_URL"].rstrip("/")
AUTH = (os.environ["WHS_FUSEKI_USER"], os.environ["WHS_FUSEKI_PASSWORD"])
SH = Namespace("http://www.w3.org/ns/shacl#")

# 1. descarregar as shapes do named graph
shapes = requests.get(
    f"{SERVER}/WHS/data",
    params={"graph": "https://w3id.org/whs/shapes"},
    headers={"Accept": "text/turtle"},
    auth=AUTH,
)
shapes.raise_for_status()

# 2. validar o default graph contra elas
r = requests.post(
    f"{SERVER}/WHS/shacl?graph=default",
    data=shapes.content,
    headers={"Content-Type": "text/turtle"},
    auth=AUTH,
)
r.raise_for_status()

report = Graph().parse(data=r.text, format="turtle")
print("conforms:", next(report.objects(predicate=SH.conforms)))
for res in report.objects(predicate=SH.result):
    print(report.value(res, SH.focusNode), report.value(res, SH.resultPath),
          report.value(res, SH.resultMessage))
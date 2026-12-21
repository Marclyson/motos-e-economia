"""Roda consultas DAX no modelo aberto no Power BI Desktop (o Analysis Services local que o Desktop sobe).

Usado por validar_medidas.py e validar_layout.py no modo --vivo. Só lê: nenhuma consulta altera o modelo.

    from pbi_vivo import Conexao
    con = Conexao()                     # acha a porta e a DLL sozinho; --porta e --dll sobrescrevem
    con.usar_medidas_do_disco(ler_modelo(pasta_sm))  # opcional: testa as medidas do disco sem reabrir o Desktop
    res = con.consultar(['EVALUATE ROW("v", [Minha medida])'])
    # [{"ok": True, "linhas": [{"[v]": 42}]}]  ou  [{"ok": False, "erro": "..."}]

Requisitos: Windows, Power BI Desktop aberto com o .pbip, e a DLL Microsoft.PowerBI.AdomdClient.dll que vem com o
Desktop (pasta bin). Na versão da Microsoft Store a pasta é protegida; passe --dll com uma cópia da DLL ou do
pacote NuGet Microsoft.AnalysisServices.AdomdClient.
"""

import glob
import json
import os
import subprocess
import tempfile
from pathlib import Path

DLLS = [
    r"C:\Program Files\Microsoft Power BI Desktop\bin\Microsoft.PowerBI.AdomdClient.dll",
    r"C:\Program Files (x86)\Microsoft Power BI Desktop\bin\Microsoft.PowerBI.AdomdClient.dll",
]
PASTAS_PORTA = [
    os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Power BI Desktop\AnalysisServicesWorkspaces"),
    os.path.expandvars(r"%USERPROFILE%\Microsoft\Power BI Desktop Store App\AnalysisServicesWorkspaces"),
]

PS = r"""
param([string]$Dll, [int]$Porta, [string]$Entrada, [string]$Saida)
$ErrorActionPreference = 'Stop'
Add-Type -Path $Dll
$tipo = [AppDomain]::CurrentDomain.GetAssemblies() | ForEach-Object { $_.GetTypes() } |
    Where-Object { $_.Name -eq 'AdomdConnection' } | Select-Object -First 1
$c = New-Object $tipo.FullName ("Data Source=localhost:$Porta")
$c.Open()
$cat = $c.GetSchemaDataSet('DBSCHEMA_CATALOGS', $null).Tables[0].Rows[0]['CATALOG_NAME']
$c.ChangeDatabase($cat)
$consultas = Get-Content -Raw -Encoding UTF8 $Entrada | ConvertFrom-Json
$res = New-Object System.Collections.ArrayList
foreach ($q in $consultas) {
    try {
        $cmd = $c.CreateCommand(); $cmd.CommandText = $q
        $r = $cmd.ExecuteReader()
        $linhas = New-Object System.Collections.ArrayList
        while ($r.Read()) {
            $o = [ordered]@{}
            for ($i = 0; $i -lt $r.FieldCount; $i++) {
                $v = $r.GetValue($i); if ($v -is [DBNull]) { $v = $null }
                if ($v -is [DateTime]) { $v = $v.ToString('s') }
                $o[$r.GetName($i)] = $v
            }
            [void]$linhas.Add([pscustomobject]$o)
        }
        $r.Close()
        [void]$res.Add([pscustomobject]@{ ok = $true; linhas = @($linhas) })
    } catch {
        [void]$res.Add([pscustomobject]@{ ok = $false; erro = $_.Exception.InnerException.Message + ' ' + $_.Exception.Message })
    }
}
$c.Close()
ConvertTo-Json -InputObject @($res) -Depth 6 -Compress | Out-File -Encoding utf8 $Saida
"""


def achar_porta() -> int | None:
    """Porta do Analysis Services do Desktop aberto mais recente (arquivo msmdsrv.port.txt, em UTF-16)."""
    arquivos = []
    for pasta in PASTAS_PORTA:
        arquivos += glob.glob(os.path.join(pasta, "*", "Data", "msmdsrv.port.txt"))
    if not arquivos:
        return None
    mais_novo = max(arquivos, key=os.path.getmtime)
    bruto = Path(mais_novo).read_bytes()
    texto = bruto.decode("utf-16-le", errors="ignore") if b"\x00" in bruto else bruto.decode("utf-8", "ignore")
    digitos = "".join(ch for ch in texto if ch.isdigit())
    return int(digitos) if digitos else None


def achar_dll() -> str | None:
    return next((d for d in DLLS if os.path.exists(d)), None)


class SemDesktop(RuntimeError):
    pass


class Conexao:
    def __init__(self, porta: int | None = None, dll: str | None = None):
        self.porta = porta or achar_porta()
        self.dll = dll or achar_dll()
        self.definir = ""  # bloco DEFINE MEASURE posto antes de cada EVALUATE (ver usar_medidas_do_disco)
        if not self.porta:
            raise SemDesktop("Power BI Desktop fechado: abra o .pbip e espere o modelo carregar (ou passe --porta).")
        if not self.dll:
            raise SemDesktop("DLL Microsoft.PowerBI.AdomdClient.dll não encontrada (passe --dll).")

    def usar_medidas_do_disco(self, modelo) -> list[str]:
        """Compara as medidas do TMDL em disco com as do modelo aberto e põe as diferentes (ou novas) como
        DEFINE MEASURE em cada consulta. Assim o validador testa os arquivos atuais sem reabrir o Desktop a cada
        correção de medida. Vale para medidas; tabela, coluna e relação novas exigem reabrir. Devolve os nomes."""
        r = self._lote(["SELECT [Name], [Expression] FROM $SYSTEM.TMSCHEMA_MEASURES"])[0]
        if not r.get("ok"):
            return []
        aberto = {ln["Name"]: " ".join(str(ln["Expression"] or "").split()) for ln in r["linhas"]}
        mudadas = [m for m in modelo.medidas
                   if not m.calculada and aberto.get(m.nome) != " ".join(m.expressao.split())]
        corpo = "".join(f"MEASURE {ref_coluna(m.tabela, m.nome)} =\n{m.expressao}\n" for m in mudadas)
        self.definir = "DEFINE\n" + corpo if mudadas else ""
        return [m.nome for m in mudadas]

    def consultar(self, consultas: list[str], lote: int = 400) -> list[dict]:
        if self.definir:
            consultas = [self.definir + q if q.lstrip().upper().startswith("EVALUATE") else q for q in consultas]
        saida = []
        for i in range(0, len(consultas), lote):
            saida += self._lote(consultas[i:i + lote])
        return saida

    def _lote(self, consultas: list[str]) -> list[dict]:
        with tempfile.TemporaryDirectory() as d:
            ps, ent, sai = (Path(d) / n for n in ("q.ps1", "q.json", "r.json"))
            ps.write_text(PS, encoding="utf-8-sig")
            ent.write_text(json.dumps(consultas, ensure_ascii=False), encoding="utf-8")
            r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps),
                                "-Dll", self.dll, "-Porta", str(self.porta), "-Entrada", str(ent), "-Saida", str(sai)],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
            if not sai.exists():
                raise SemDesktop(f"Falha ao consultar o modelo na porta {self.porta}: {r.stderr.strip()[:500]}")
            dados = json.loads(sai.read_text(encoding="utf-8-sig") or "[]")
            return dados if isinstance(dados, list) else [dados]


def literal_dax(v) -> str | None:
    """Valor de uma coluna como literal DAX para TREATAS; None quando o tipo não é suportado."""
    if isinstance(v, bool):
        return "TRUE ()" if v else "FALSE ()"
    if isinstance(v, int | float):
        return repr(v)
    if isinstance(v, str):
        return '"' + v.replace('"', '""') + '"'
    return None


def ref_coluna(tabela: str, coluna: str) -> str:
    return "'" + tabela.replace("'", "''") + "'[" + coluna.replace("]", "]]") + "]"


def ref_medida(nome: str) -> str:
    return "[" + nome.replace("]", "]]") + "]"

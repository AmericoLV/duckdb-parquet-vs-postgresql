"""Medição de recursos: tempo, memória, processador e disco.

  memoria_livre_mb() ... memória física livre no computador agora
  medir_processo() ..... memória máxima, tempo de processador e bytes lidos e
                         gravados de um processo do Windows que já terminou
  gravar_csv() ......... grava uma tabela de medições (UTF-8, vírgula)
  nome_medicao() ....... nome do arquivo de uma execução: <prefixo>_<data>_<hora>_<recorte>

Os contadores vêm da API do Windows (psapi e kernel32), lidos com ctypes, então
não precisa instalar nada. Fora do Windows, as funções devolvem valores vazios.
"""
import csv
import ctypes
import sys

MB = 2 ** 20

if sys.platform == "win32":
    from ctypes import wintypes

    class _MemoriaProcesso(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]

    class _IoProcesso(ctypes.Structure):
        _fields_ = [(nome, ctypes.c_ulonglong) for nome in (
            "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
            "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

    class _MemoriaSistema(ctypes.Structure):
        _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD),
                    *[(nome, ctypes.c_ulonglong) for nome in (
                        "ullTotalPhys", "ullAvailPhys", "ullTotalPageFile", "ullAvailPageFile",
                        "ullTotalVirtual", "ullAvailVirtual", "ullAvailExtendedVirtual")]]

    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _psapi = ctypes.WinDLL("psapi", use_last_error=True)
    _psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
    _k32.GetProcessIoCounters.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
    _k32.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
    _k32.GlobalMemoryStatusEx.argtypes = [ctypes.c_void_p]


def memoria_livre_mb():
    """Memória física livre no computador, em MB (None fora do Windows)."""
    if sys.platform != "win32":
        return None
    estado = _MemoriaSistema()
    estado.dwLength = ctypes.sizeof(estado)
    _k32.GlobalMemoryStatusEx(ctypes.byref(estado))
    return estado.ullAvailPhys / MB


def medir_processo(processo):
    """Memória máxima (MB), tempo de processador (s) e MB lidos e gravados de um
    processo que já terminou. O subprocess.Popen mantém o handle do processo
    aberto, então os contadores ainda podem ser lidos depois do fim."""
    if sys.platform != "win32":
        return {}
    handle = wintypes.HANDLE(int(processo._handle))
    memoria, contadores = _MemoriaProcesso(), _IoProcesso()
    memoria.cb = ctypes.sizeof(memoria)
    tempos = [wintypes.FILETIME() for _ in range(4)]   # criação, fim, kernel, usuário
    if not (_psapi.GetProcessMemoryInfo(handle, ctypes.byref(memoria), memoria.cb)
            and _k32.GetProcessIoCounters(handle, ctypes.byref(contadores))
            and _k32.GetProcessTimes(handle, *(ctypes.byref(t) for t in tempos))):
        return {}

    def segundos(ft):
        return ((ft.dwHighDateTime << 32) | ft.dwLowDateTime) / 1e7

    return {"memoria_maxima_mb": memoria.PeakWorkingSetSize / MB,
            "cpu_segundos": segundos(tempos[2]) + segundos(tempos[3]),
            "lidos_mb": contadores.ReadTransferCount / MB,
            "gravados_mb": contadores.WriteTransferCount / MB}


def nome_medicao(pasta, prefixo, inicio, rotulo):
    """medicoes\\<etapa>\\<prefixo>_<AAAA-MM-DD>_<HHMM>_<rótulo do recorte>, sem extensão.

    O rótulo vem de esquema.rotulo_recorte() (ex.: dados_4781400). Se já existe
    uma medição com esse nome (duas execuções no mesmo minuto), acrescenta _2,
    _3... Uma medição nunca substitui outra."""
    base = pasta / f"{prefixo}_{inicio:%Y-%m-%d_%H%M}_{rotulo}"
    candidato, n = base, 2
    while pasta.is_dir() and any(pasta.glob(candidato.name + "*")):
        candidato, n = base.with_name(f"{base.name}_{n}"), n + 1
    return candidato


def gravar_csv(caminho, cabecalho, linhas):
    """Grava uma tabela de medições. Cria a pasta, se preciso, e nunca grava por cima."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with open(caminho, "x", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(cabecalho)
        w.writerows(linhas)

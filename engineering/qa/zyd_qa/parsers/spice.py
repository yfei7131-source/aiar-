"""SPICE netlist (.cir), device library (.lib), ngspice .log, and wrdata waveform parsers."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple


@dataclass
class SpiceSubckt:
    name: str
    pins: List[str]
    params: Dict[str, str] = field(default_factory=dict)
    instances: List[str] = field(default_factory=list)
    behavioral_sources: List[str] = field(default_factory=list)
    models_referenced: List[str] = field(default_factory=list)


@dataclass
class ParsedSpiceLibrary:
    path: Path
    subckts: Dict[str, SpiceSubckt] = field(default_factory=dict)
    models: Dict[str, str] = field(default_factory=dict)
    raw_lines: List[str] = field(default_factory=list)


@dataclass
class SpiceStimulus:
    tran_lines: List[str] = field(default_factory=list)
    sources: Dict[str, str] = field(default_factory=dict)  # V*/I* -> normalized line
    load_elements: Dict[str, str] = field(default_factory=dict)  # R_LD*/R_LOAD*/S_LD* -> normalized line
    params: Dict[str, str] = field(default_factory=dict)
    temp_lines: List[str] = field(default_factory=list)
    ic_lines: List[str] = field(default_factory=list)
    meas_targets: Dict[str, str] = field(default_factory=dict)  # meas_name -> normalized statement


@dataclass
class ParsedSpiceNetlist:
    path: Path
    title: str
    includes: List[str] = field(default_factory=list)
    subckts_defined: Dict[str, SpiceSubckt] = field(default_factory=dict)
    subckt_calls: List[Tuple[str, str, str]] = field(default_factory=list)  # (inst, subckt_guess, raw_line)
    passive_values: Dict[str, str] = field(default_factory=dict)
    stimulus: SpiceStimulus = field(default_factory=SpiceStimulus)
    wrdata_files: List[str] = field(default_factory=list)


@dataclass
class ParsedNgspiceLog:
    path: Path
    exists: bool
    measurements: Dict[str, float] = field(default_factory=dict)
    failed_measurements: List[str] = field(default_factory=list)
    error_lines: List[str] = field(default_factory=list)
    convergence_errors: List[str] = field(default_factory=list)
    data_rows: Optional[int] = None
    done_marker: bool = False
    has_fatal_error: bool = False


def _unwrap_continuations(text: str) -> List[str]:
    out: List[str] = []
    for raw in text.splitlines():
        s = raw.strip()
        if not s:
            continue
        if s.startswith("+") and out:
            out[-1] = out[-1] + " " + s[1:].strip()
        else:
            out.append(s)
    return out


def _norm_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip())


def parse_spice_library(path: Path) -> ParsedSpiceLibrary:
    """Parse a SPICE .lib file into subcircuit definitions and .model declarations."""
    lines = _unwrap_continuations(path.read_text(encoding="utf-8", errors="replace"))
    subckts: Dict[str, SpiceSubckt] = {}
    models: Dict[str, str] = {}
    cur: Optional[SpiceSubckt] = None

    for ln in lines:
        if ln.startswith("*"):
            continue
        low = ln.lower()
        if low.startswith(".subckt "):
            toks = ln.split()
            name = toks[1] if len(toks) > 1 else ""
            pins: List[str] = []
            params: Dict[str, str] = {}
            in_params = False
            for t in toks[2:]:
                if t.upper() == "PARAMS:":
                    in_params = True
                    continue
                if "=" in t:
                    in_params = True
                    k, v = t.split("=", 1)
                    params[k.upper()] = v
                elif not in_params:
                    pins.append(t)
            cur = SpiceSubckt(name=name, pins=pins, params=params)
            subckts[name] = cur
            continue
        if low.startswith(".ends"):
            cur = None
            continue
        if low.startswith(".model "):
            toks = ln.split()
            if len(toks) >= 3:
                models[toks[1]] = _norm_ws(ln)
            continue
        if cur is not None:
            cur.instances.append(_norm_ws(ln))
            if low.startswith("b"):
                cur.behavioral_sources.append(_norm_ws(ln))
            elif low.startswith(("d", "q", "m")):
                toks = ln.split()
                if len(toks) >= 4:
                    cur.models_referenced.append(toks[-1])

    return ParsedSpiceLibrary(path=path, subckts=subckts, models=models, raw_lines=lines)


def parse_spice_netlist(path: Path) -> ParsedSpiceNetlist:
    """Parse a SPICE .cir netlist extracting includes, subckt calls, passive components, and test stimuli."""
    raw_text = path.read_text(encoding="utf-8", errors="replace")
    lines = _unwrap_continuations(raw_text)
    title = lines[0] if lines else ""
    includes: List[str] = []
    subckts_defined: Dict[str, SpiceSubckt] = {}
    subckt_calls: List[Tuple[str, str, str]] = []
    passive_values: Dict[str, str] = {}
    wrdata_files: List[str] = []
    stim = SpiceStimulus()

    cur_sub: Optional[SpiceSubckt] = None
    in_control = False

    for ln in lines[1:]:
        if ln.startswith("*"):
            continue
        nln = _norm_ws(ln)
        low = nln.lower()
        if low.startswith(".control"):
            in_control = True
            continue
        if low.startswith(".endc"):
            in_control = False
            continue
        if low.startswith(".subckt "):
            toks = nln.split()
            cur_sub = SpiceSubckt(name=toks[1], pins=[t for t in toks[2:] if "=" not in t and t.upper() != "PARAMS:"])
            subckts_defined[cur_sub.name] = cur_sub
            continue
        if low.startswith(".ends"):
            cur_sub = None
            continue
        if cur_sub is not None:
            cur_sub.instances.append(nln)
            if low.startswith("b"):
                cur_sub.behavioral_sources.append(nln)
            continue

        if in_control:
            if low.startswith("meas "):
                toks = nln.split()
                if len(toks) >= 3:
                    stim.meas_targets[toks[2].lower()] = nln
            elif low.startswith("wrdata "):
                toks = nln.split()
                if len(toks) >= 2:
                    wrdata_files.append(toks[1])
            elif low.startswith("tran "):
                stim.tran_lines.append("." + nln)
            continue

        if low.startswith((".include ", ".inc ", ".lib ")):
            toks = nln.split()
            if len(toks) >= 2:
                includes.append(toks[1].strip('"').strip("'"))
        elif low.startswith(".tran "):
            stim.tran_lines.append(nln)
        elif low.startswith(".temp "):
            stim.temp_lines.append(nln)
        elif low.startswith(".ic "):
            stim.ic_lines.append(nln)
        elif low.startswith(".param "):
            for m in re.finditer(r"([A-Za-z0-9_]+)\s*=\s*([^\s]+)", nln[7:]):
                stim.params[m.group(1).lower()] = m.group(2)
        elif low.startswith(".meas "):
            toks = nln.split()
            if len(toks) >= 3:
                stim.meas_targets[toks[2].lower()] = nln
        elif low.startswith(("v", "i")) and not low.startswith("."):
            toks = nln.split()
            if toks:
                stim.sources[toks[0].lower()] = nln
        elif low.startswith("s") and not low.startswith("."):
            toks = nln.split()
            if toks and (toks[0].lower().startswith(("s_ld", "s_load", "s_sw", "s_flt", "s_ovl", "s_")) ):
                stim.load_elements[toks[0].lower()] = nln
        elif low.startswith(("r", "c", "l")) and not low.startswith("."):
            toks = nln.split()
            if len(toks) >= 4:
                name_l = toks[0].lower()
                passive_values[name_l] = toks[3]
                if any(k in name_l for k in ("r_ld", "rld", "r_load", "rload", "r_fault", "r_short")):
                    stim.load_elements[name_l] = nln
        elif low.startswith("x") and not low.startswith("."):
            toks = nln.split()
            if len(toks) >= 3:
                # Subckt name is last token before PARAMS: / key=val tokens
                non_param = [t for t in toks[1:] if "=" not in t and t.upper() != "PARAMS:"]
                sub_name = non_param[-1] if non_param else ""
                subckt_calls.append((toks[0], sub_name, nln))

    return ParsedSpiceNetlist(
        path=path,
        title=title,
        includes=includes,
        subckts_defined=subckts_defined,
        subckt_calls=subckt_calls,
        passive_values=passive_values,
        stimulus=stim,
        wrdata_files=wrdata_files,
    )


def parse_ngspice_log(path: Path) -> ParsedNgspiceLog:
    """Parse an ngspice batch log, capturing both measurements AND explicit measurement/solver failures."""
    if not path.exists():
        return ParsedNgspiceLog(path=path, exists=False)

    txt = path.read_text(encoding="utf-8", errors="replace")
    meas: Dict[str, float] = {}
    failed_meas: List[str] = []
    err_lines: List[str] = []
    conv_errs: List[str] = []
    data_rows: Optional[int] = None
    done_marker = False

    for raw in txt.splitlines():
        ln = raw.strip()
        if not ln:
            continue
        m_val = re.match(r"^([a-zA-Z0-9_]+)\s*=\s*([-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)", ln)
        if m_val:
            meas[m_val.group(1).lower()] = float(m_val.group(2))
            continue
        m_fail = re.match(r"^meas\s+\w+\s+([a-zA-Z0-9_]+)\b.*\bfailed!", ln, re.IGNORECASE)
        if m_fail:
            failed_meas.append(m_fail.group(1).lower())
            err_lines.append(ln)
            continue
        m_rows = re.match(r"^No\.\s*of\s*Data\s*Rows\s*:\s*(\d+)", ln, re.IGNORECASE)
        if m_rows:
            data_rows = int(m_rows.group(1))
            continue
        if re.search(r"ngspice[- ]\d+\s+done", ln, re.IGNORECASE):
            done_marker = True
        low = ln.lower()
        if low.startswith("error:") or "simulation interrupted" in low or "aborted" in low:
            err_lines.append(ln)
        if any(
            k in low
            for k in (
                "timestep too small",
                "singular matrix",
                "tran simulation(s) aborted",
                "doanalyses:",
                "failed to find dc",
                "no such file or directory",
                "cannot find model",
                "unknown subckt",
            )
        ):
            conv_errs.append(ln)

    has_fatal = bool(conv_errs) or (data_rows == 0)
    return ParsedNgspiceLog(
        path=path,
        exists=True,
        measurements=meas,
        failed_measurements=sorted(set(failed_meas)),
        error_lines=err_lines,
        convergence_errors=conv_errs,
        data_rows=data_rows,
        done_marker=done_marker,
        has_fatal_error=has_fatal,
    )


def parse_wrdata(path: Path) -> Optional[Tuple[List[str], List[List[float]]]]:
    """Parse ngspice wrdata ASCII output file."""
    if not path.exists():
        return None
    lines = [ln.strip() for ln in path.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
    if len(lines) < 2:
        return None
    # First line may be header or numeric row
    first_parts = lines[0].split()
    header: List[str] = []
    start_idx = 0
    try:
        [float(x) for x in first_parts]
        header = [f"col_{i}" for i in range(len(first_parts))]
    except ValueError:
        header = first_parts
        start_idx = 1

    rows: List[List[float]] = []
    for ln in lines[start_idx:]:
        parts = ln.split()
        try:
            rows.append([float(x) for x in parts])
        except ValueError:
            continue
    return (header, rows) if rows else None

from __future__ import annotations

from pathlib import Path

import streamlit as st

from ai.llm_client import LLMClient
from analyzer.dependency_graph import DependencyGraphBuilder
from parser.ast_parser import ASTParser
from refactor.project_builder import ProjectBuilder
from validator.compiler import Compiler

st.set_page_config(page_title="C Modularizer", layout="wide")
st.title("Monolithic C to Modular C")

parser = ASTParser()
graph_builder = DependencyGraphBuilder()
llm = LLMClient()
builder = ProjectBuilder()
compiler = Compiler()

uploaded = st.file_uploader("Upload .c file", type=["c"])

if uploaded is None:
    st.info("Upload a C file to begin.")
else:
    source = uploaded.read().decode("utf-8", errors="ignore")

    try:
        parsed = parser.parse(source)
    except Exception as exc:
        st.error(f"Parse failed: {exc}")
        st.stop()

    graph = graph_builder.build(parsed)
    graph_dict = graph_builder.to_dict(graph)

    c1, c2, c3 = st.columns(3)
    with c1:
        st.subheader("Detected Functions")
        st.write(sorted(parsed.functions.keys()))
    with c2:
        st.subheader("Detected Structs")
        st.write([s.split("{", 1)[0].strip() for s in parsed.structs] or ["None"])
    with c3:
        st.subheader("Detected Globals")
        st.write([g.name for g in parsed.globals] or ["None"])

    if st.button("Convert to Modular", type="primary"):
        function_names = sorted(parsed.functions.keys())
        try:
            grouping = llm.group_functions(function_names=function_names, call_graph=graph_dict)
        except Exception as exc:
            st.warning(f"LLM grouping failed, fallback used: {exc}")
            grouping = {"module_core": [f for f in function_names if f != "main"]}

        st.subheader("Module Grouping")
        st.json(grouping)

        project_dir = builder.build(parsed, grouping)
        ok, cmd, output = compiler.compile(project_dir)

        st.subheader("Compilation Result")
        st.code(cmd, language="bash")
        if ok:
            st.success("Compilation successful")
        else:
            st.error("Compilation failed")
        st.code(output or "No compiler output", language="text")

        zip_path = builder.zip_project(project_dir)
        st.download_button(
            "Download modular project ZIP",
            data=Path(zip_path).read_bytes(),
            file_name="modular_c_project.zip",
            mime="application/zip",
        )

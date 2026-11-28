"""
Módulo de Gráficos Interactivos con Plotly
"""

import plotly.express as px
import plotly.graph_objects as go
import pandas as pd


def plot_evolution_lines(evo_df: pd.DataFrame, title: str = "Evolución Mensual: Créditos Directos vs Depósitos") -> go.Figure:
    """
    Construye el gráfico de líneas de evolución temporal de Créditos Directos y Depósitos.
    """
    fig = go.Figure()

    if evo_df.empty:
        fig.update_layout(
            annotations=[dict(text="No hay datos para la selección actual", showarrow=False, font=dict(size=16))]
        )
        return fig

    # Traza de Créditos Directos
    fig.add_trace(
        go.Scatter(
            x=evo_df["Periodo_Label"],
            y=evo_df["Total_Creditos_Millones"],
            mode="lines+markers+text",
            name="Créditos Directos",
            line=dict(color="#0066cc", width=3.5),
            marker=dict(size=8, color="#004080"),
            text=[f"S/. {v:,.1f} M" for v in evo_df["Total_Creditos_Millones"]],
            textposition="top center",
            textfont=dict(size=11, family="Segoe UI, sans-serif"),
            hovertemplate="<b>Créditos Directos</b><br>Periodo: %{x}<br>Saldo: S/. %{y:,.1f} Millones<extra></extra>",
        )
    )

    # Traza de Depósitos
    fig.add_trace(
        go.Scatter(
            x=evo_df["Periodo_Label"],
            y=evo_df["Total_Depositos_Millones"],
            mode="lines+markers+text",
            name="Total Depósitos",
            line=dict(color="#00b074", width=3.5, dash="dash"),
            marker=dict(size=8, color="#008055"),
            text=[f"S/. {v:,.1f} M" for v in evo_df["Total_Depositos_Millones"]],
            textposition="bottom center",
            textfont=dict(size=11, family="Segoe UI, sans-serif"),
            hovertemplate="<b>Total Depósitos</b><br>Periodo: %{x}<br>Saldo: S/. %{y:,.1f} Millones<extra></extra>",
        )
    )

    fig.update_layout(
        title=dict(
            text=f"<b>{title}</b>",
            font=dict(size=16, color="#1e293b", family="Segoe UI, sans-serif"),
            x=0.01,
            y=0.96,
        ),
        xaxis=dict(
            title=None,
            showgrid=False,
            tickfont=dict(size=12, color="#475569"),
            linecolor="#cbd5e1",
        ),
        yaxis=dict(
            title=dict(text="Saldo (Millones de Soles)", font=dict(size=12, color="#475569")),
            showgrid=True,
            gridcolor="#f1f5f9",
            tickformat=",.0f",
            tickprefix="S/. ",
            ticksuffix=" M",
            tickfont=dict(size=11, color="#64748b"),
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            font=dict(size=12, family="Segoe UI"),
            bgcolor="rgba(255, 255, 255, 0.7)",
        ),
        hovermode="x unified",
        margin=dict(l=60, r=40, t=60, b=40),
        height=380,
        plot_bgcolor="#ffffff",
        paper_bgcolor="#ffffff",
    )

    return fig


def plot_top_ranking(
    df: pd.DataFrame,
    metric_col: str = "Total_Creditos_Directos",
    metric_label: str = "Créditos Directos",
    top_n: int = 10,
    color_hex: str = "#0066cc",
) -> go.Figure:
    """Genera gráfico de barras horizontales con el ranking de principales entidades."""
    if df.empty:
        return go.Figure()

    grp = (
        df.groupby("Empresa")[metric_col]
        .sum()
        .reset_index()
        .sort_values(metric_col, ascending=True)
    )
    grp["Valor_M"] = grp[metric_col] / 1000.0
    top_df = grp.tail(top_n)

    fig = go.Figure(
        go.Bar(
            x=top_df["Valor_M"],
            y=top_df["Empresa"],
            orientation="h",
            marker=dict(color=color_hex, opacity=0.85, line=dict(width=1, color=color_hex)),
            text=[f" S/. {v:,.1f} M " for v in top_df["Valor_M"]],
            textposition="outside",
            textfont=dict(size=10, color="#1e293b"),
            hovertemplate="<b>%{y}</b><br>" + metric_label + ": S/. %{x:,.1f} Millones<extra></extra>",
        )
    )

    fig.update_layout(
        title=dict(text=f"<b>Top {top_n} Entidades por {metric_label}</b>", font=dict(size=14, color="#1e293b"), x=0.01),
        xaxis=dict(
            title="Saldo (Millones de S/.)",
            showgrid=True,
            gridcolor="#f1f5f9",
            tickformat=",.0f",
            ticksuffix=" M",
        ),
        yaxis=dict(title=None, tickfont=dict(size=11, color="#334155")),
        margin=dict(l=10, r=60, t=40, b=30),
        height=380,
        plot_bgcolor="#ffffff",
        paper_bgcolor="#ffffff",
    )
    return fig


def plot_composition_donut(df: pd.DataFrame, metric_col: str, title: str) -> go.Figure:
    """Gráfico de dona para distribución por tipo de institución o modalidad."""
    if df.empty:
        return go.Figure()

    grp = df.groupby("Tipo_Institucion")[metric_col].sum().reset_index()
    grp = grp[grp[metric_col] > 0]

    colors = ["#0066cc", "#00b074", "#f59e0b", "#8b5cf6", "#ec4899", "#3b82f6"]

    fig = go.Figure(
        data=[
            go.Pie(
                labels=grp["Tipo_Institucion"],
                values=grp[metric_col],
                hole=0.45,
                marker=dict(colors=colors),
                textinfo="label+percent",
                hovertemplate="<b>%{label}</b><br>Saldo: S/. %{value:,.0f} mil<br>Participación: %{percent}<extra></extra>",
            )
        ]
    )

    fig.update_layout(
        title=dict(text=f"<b>{title}</b>", font=dict(size=14, color="#1e293b"), x=0.01),
        margin=dict(l=20, r=20, t=40, b=20),
        height=320,
        showlegend=False,
    )
    return fig

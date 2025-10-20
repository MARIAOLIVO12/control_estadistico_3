import os
import pandas as pd
import plotly.graph_objects as go
from dash import Dash, html, dcc, Input, Output, State

# ---------------- CONFIGURACIÓN INICIAL ----------------
app = Dash(__name__)
server = app.server  # Necesario para despliegue (Render, etc.)

# Ruta del logo
logo_path = "assets/logo.png"  # Asegúrate que el archivo esté dentro de /assets

# ---------------- LAYOUT ----------------
app.layout = html.Div([
    html.Div([
        html.Img(src="/assets/logo.png", style={"width": "180px", "margin-bottom": "20px"}),
        html.H2("Control Estadístico de Procesos", style={"textAlign": "center", "color": "#003366"}),
    ], style={"textAlign": "center"}),

    html.Div([
        dcc.Upload(
            id="upload-data",
            children=html.Div(["Arrastra o selecciona un archivo CSV o Excel aquí"]),
            style={
                "width": "60%",
                "height": "60px",
                "lineHeight": "60px",
                "borderWidth": "2px",
                "borderStyle": "dashed",
                "borderRadius": "10px",
                "textAlign": "center",
                "margin": "20px auto",
                "cursor": "pointer",
                "backgroundColor": "#f9f9f9"
            },
            multiple=False
        ),
        html.Div(id="file-name", style={"textAlign": "center", "color": "gray", "marginTop": "10px"})
    ]),

    html.Div(id="alerta", style={"textAlign": "center", "marginTop": "20px"}),

    html.Div([
        dcc.Graph(id="grafico-xr", style={"margin": "40px"}),
        dcc.Graph(id="grafico-xs", style={"margin": "40px"})
    ])
])

# ---------------- FUNCIONES AUXILIARES ----------------
def calcular_graficos(df):
    try:
        df = df.dropna(how='all', axis=0).dropna(how='all', axis=1)
        df_numeric = df.select_dtypes(include=['number'])

        if df_numeric.empty:
            for col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')
            df_numeric = df.select_dtypes(include=['number'])

        cols_to_drop = []
        for col in df_numeric.columns:
            col_lower = str(col).lower()
            if any(word in col_lower for word in ['subgrupo', 'hora', 'tiempo', 'id', 'muestra']):
                cols_to_drop.append(col)

        if cols_to_drop:
            df_numeric = df_numeric.drop(columns=cols_to_drop)

        if df_numeric.empty or len(df_numeric.columns) == 0:
            raise ValueError("No se encontraron columnas numéricas válidas en el archivo.")

        datos = pd.DataFrame()
        datos["Subgrupo"] = range(1, len(df_numeric) + 1)
        datos["Media"] = df_numeric.mean(axis=1)
        datos["Rango"] = df_numeric.max(axis=1) - df_numeric.min(axis=1)
        datos["DesvEst"] = df_numeric.std(axis=1)
        datos = datos.dropna()

        # Constantes para n=5
        A2, D3, D4, B3, B4 = 0.577, 0, 2.114, 0, 2.089

        Xb = datos["Media"].mean()
        Rb = datos["Rango"].mean()
        Sb = datos["DesvEst"].mean()

        UCLx = Xb + A2 * Rb
        LCLx = Xb - A2 * Rb
        UCLr = D4 * Rb
        LCLr = D3 * Rb
        UCLs = B4 * Sb
        LCLs = B3 * Sb

        datos["FueraControl_X"] = (datos["Media"] > UCLx) | (datos["Media"] < LCLx)
        datos["FueraControl_S"] = (datos["DesvEst"] > UCLs) | (datos["DesvEst"] < LCLs)

        fuera_x = datos[datos["FueraControl_X"]]
        fuera_s = datos[datos["FueraControl_S"]]

        # ---------- GRÁFICO X̅-R ----------
        fig_xr = go.Figure()
        fig_xr.add_trace(go.Scatter(
            x=datos["Subgrupo"], y=datos["Media"], mode="lines+markers", name="Media", marker=dict(size=8, color="blue")
        ))

        if not fuera_x.empty:
            fig_xr.add_trace(go.Scatter(
                x=fuera_x["Subgrupo"], y=fuera_x["Media"], mode="markers+text", name="Fuera de control",
                marker=dict(size=12, color="red", symbol="x"), text=["⚠" for _ in fuera_x["Media"]],
                textposition="top center"
            ))

        fig_xr.add_hline(y=UCLx, line_dash="dash", line_color="red", annotation_text="UCL")
        fig_xr.add_hline(y=Xb, line_dash="dot", line_color="green", annotation_text="Media")
        fig_xr.add_hline(y=LCLx, line_dash="dash", line_color="red", annotation_text="LCL")
        fig_xr.update_layout(title="Gráfico X̅-R (Medias)", plot_bgcolor="white", paper_bgcolor="white")

        # ---------- GRÁFICO X̅-S ----------
        fig_xs = go.Figure()
        fig_xs.add_trace(go.Scatter(
            x=datos["Subgrupo"], y=datos["DesvEst"], mode="lines+markers", name="Desv. Estándar", marker=dict(size=8, color="blue")
        ))

        if not fuera_s.empty:
            fig_xs.add_trace(go.Scatter(
                x=fuera_s["Subgrupo"], y=fuera_s["DesvEst"], mode="markers+text", name="Fuera de control",
                marker=dict(size=12, color="red", symbol="x"), text=["⚠" for _ in fuera_s["DesvEst"]],
                textposition="top center"
            ))

        fig_xs.add_hline(y=UCLs, line_dash="dash", line_color="red", annotation_text="UCL")
        fig_xs.add_hline(y=Sb, line_dash="dot", line_color="green", annotation_text="Media")
        fig_xs.add_hline(y=LCLs, line_dash="dash", line_color="red", annotation_text="LCL")
        fig_xs.update_layout(title="Gráfico X̅-S (Desviaciones Estándar)", plot_bgcolor="white", paper_bgcolor="white")

        # ---------- ALERTAS ----------
        if not fuera_x.empty or not fuera_s.empty:
            alerta_html = html.Div([
                html.H3("⚠ Se detectaron puntos fuera de control", style={"color": "red"}),
                html.P(f"Puntos fuera en gráfico X̅: {len(fuera_x)}", style={"color": "red"}),
                html.P(f"Puntos fuera en gráfico S: {len(fuera_s)}", style={"color": "red"})
            ])
        else:
            alerta_html = html.Div([html.H3("✓ Todos los puntos están bajo control", style={"color": "green"})])

        return fig_xr, fig_xs, alerta_html, None

    except Exception as e:
        error_msg = html.Div([
            html.H3("⚠ Error al procesar los datos", style={"color": "red"}),
            html.P(f"Detalle: {str(e)}", style={"color": "gray", "fontSize": "14px"})
        ])
        return go.Figure(), go.Figure(), error_msg, str(e)


# ---------------- CALLBACK ----------------
@app.callback(
    [Output("grafico-xr", "figure"),
     Output("grafico-xs", "figure"),
     Output("alerta", "children"),
     Output("file-name", "children")],
    [Input("upload-data", "contents")],
    [State("upload-data", "filename")]
)
def actualizar_graficos(contents, filename):
    if contents is None:
        return go.Figure(), go.Figure(), "", ""

    try:
        import base64, io
        content_type, content_string = contents.split(',')
        decoded = base64.b64decode(content_string)

        if filename.endswith('.csv'):
            df = pd.read_csv(io.StringIO(decoded.decode('utf-8')))
        elif filename.endswith(('.xlsx', '.xls')):
            df = pd.read_excel(io.BytesIO(decoded), engine='openpyxl')
        else:
            return go.Figure(), go.Figure(), html.Div("⚠ Formato no válido"), f"❌ {filename}"

        fig_xr, fig_xs, alerta_html, error = calcular_graficos(df)
        return fig_xr, fig_xs, alerta_html, f"✓ Archivo cargado: {filename}"

    except Exception as e:
        return go.Figure(), go.Figure(), html.Div(f"⚠ Error: {str(e)}"), f"❌ {filename}"


# ---------------- MAIN ----------------
if __name__ == "__main__":
    app.run_server(debug=True)

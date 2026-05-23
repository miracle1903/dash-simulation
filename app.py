
import os
import dash
from dash import dcc, html, Input, Output, State, dash_table
import plotly.graph_objs as go
import numpy as np
import pandas as pd
import base64
import io
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

app = dash.Dash(__name__, title="帝国化学公司 R&D 仿真分析")
server = app.server  # 供 gunicorn 使用

# ==================== Excel参数解析 ====================
def parse_excel(contents):
    content_type, content_string = contents.split(',')
    decoded = base64.b64decode(content_string)
    return pd.ExcelFile(io.BytesIO(decoded))

def get_all_params_from_excel(excel_file, sheet_name='Sheet1'):
    df = excel_file.parse(sheet_name, header=None)
    params = {}
    
    # 完整的参数映射（根据你的Excel实际布局）
    # 参数名称: (行号, 列号, 默认值)
    param_mapping = {
        # 收益部分
        '收益均值': (3, 2, 2500),
        '收益波动': (4, 2, 0.5),
        # 研究部分
        '研究费用均值': (6, 2, 80),
        '研究费用波动': (7, 2, 0.25),
        '研究成功率均值': (8, 2, 0.6),
        '研究成功率波动': (9, 2, 0.15),
        # 工艺开发
        '工艺开发费用均值': (11, 2, 300),
        '工艺开发费用波动': (12, 2, 0.25),
        # 市场开发
        '市场开发费用均值': (14, 2, 20),
        '市场开发费用波动': (15, 2, 0.25),
        '市场开发成功率均值': (16, 2, 0.6),
        '市场开发成功率波动': (17, 2, 0.15),
        # 初步开发
        '初步开发成本均值': (19, 2, 50),
        '初步开发成本波动': (20, 2, 0.25),
        # 董事会
        '董事会批准率均值': (22, 2, 0.8),
        '董事会批准率波动': (23, 2, 0.2),
        # 商业开发
        '商业开发费均值': (25, 2, 100),
        '商业开发费波动': (26, 2, 0.25),
        # 商业成功
        '商业成功概率均值': (28, 2, 0.8),
        '商业成功概率波动': (29, 2, 0.2),
    }
    
    for name, (row, col, default) in param_mapping.items():
        try:
            # 转换为0索引
            value = df.iloc[row - 1, col - 1]
            if pd.notna(value):
                params[name] = float(value)
                print(f"✓ 读取 {name}: {value}")
            else:
                params[name] = default
                print(f"⚠️ {name} 为空，使用默认值: {default}")
        except Exception as e:
            params[name] = default
            print(f"❌ 读取 {name} 失败: {e}，使用默认值: {default}")
    
    return params

# ==================== 仿真函数 ====================
def run_full_simulation(params, n_simulations=3000):
    #np.random.seed(42)
    
    # 收益（均匀分布）
    收益 = np.random.uniform(
        params['收益均值'] * (1 - params['收益波动']), 
        params['收益均值'] * (1 + params['收益波动']), 
        n_simulations
    )
    
    # 各项成本（均匀分布）
    研究费用 = np.random.uniform(
        params['研究费用均值'] * (1 - params['研究费用波动']),
        params['研究费用均值'] * (1 + params['研究费用波动']), 
        n_simulations
    )
    工艺开发费用 = np.random.uniform(
        params['工艺开发费用均值'] * (1 - params['工艺开发费用波动']),
        params['工艺开发费用均值'] * (1 + params['工艺开发费用波动']), 
        n_simulations
    )
    市场开发费用 = np.random.uniform(
        params['市场开发费用均值'] * (1 - params['市场开发费用波动']),
        params['市场开发费用均值'] * (1 + params['市场开发费用波动']), 
        n_simulations
    )
    初步开发成本 = np.random.uniform(
        params['初步开发成本均值'] * (1 - params['初步开发成本波动']),
        params['初步开发成本均值'] * (1 + params['初步开发成本波动']), 
        n_simulations
    )
    商业开发费 = np.random.uniform(
        params['商业开发费均值'] * (1 - params['商业开发费波动']),
        params['商业开发费均值'] * (1 + params['商业开发费波动']), 
        n_simulations
    )
    
    # 成功概率（正态分布，截断）
    def gen_prob(mean, wave):
        std = wave / 2
        probs = np.random.normal(mean, std, n_simulations)
        return np.clip(probs, 0, 1)
    
    研究成功 = np.random.random(n_simulations) < gen_prob(params['研究成功率均值'], params['研究成功率波动'])
    市场开发成功 = np.random.random(n_simulations) < gen_prob(params['市场开发成功率均值'], params['市场开发成功率波动'])
    董事会批准 = np.random.random(n_simulations) < gen_prob(params['董事会批准率均值'], params['董事会批准率波动'])
    商业成功 = np.random.random(n_simulations) < gen_prob(params['商业成功概率均值'], params['商业成功概率波动'])
    
    npv_values = []
    成功案例 = 0
    
    for i in range(n_simulations):
        if 研究成功[i]:
            total_cost = 研究费用[i] + 工艺开发费用[i] + 市场开发费用[i]
            if 市场开发成功[i]:
                total_cost += 初步开发成本[i]
                if 董事会批准[i]:
                    total_cost += 商业开发费[i]
                    if 商业成功[i]:
                        npv = 收益[i] - total_cost
                        成功案例 += 1
                    else:
                        npv = -total_cost
                else:
                    npv = -total_cost
            else:
                npv = -total_cost
        else:
            npv = -研究费用[i]
        npv_values.append(npv)
    
    return np.array(npv_values), 成功案例, n_simulations

# ==================== 默认参数 ====================
DEFAULT_PARAMS = {
    '收益均值': 2500, '收益波动': 0.5,
    '研究费用均值': 80, '研究费用波动': 0.25,
    '研究成功率均值': 0.6, '研究成功率波动': 0.15,
    '工艺开发费用均值': 300, '工艺开发费用波动': 0.25,
    '市场开发费用均值': 20, '市场开发费用波动': 0.25,
    '市场开发成功率均值': 0.6, '市场开发成功率波动': 0.15,
    '初步开发成本均值': 50, '初步开发成本波动': 0.25,
    '董事会批准率均值': 0.8, '董事会批准率波动': 0.2,
    '商业开发费均值': 100, '商业开发费波动': 0.25,
    '商业成功概率均值': 0.8, '商业成功概率波动': 0.2,
}

# ==================== 布局 ====================
app.layout = html.Div([
    html.H1("🏭 帝国化学公司 - 蒽醌R&D项目仿真分析系统", 
            style={'textAlign': 'center', 'color': '#2c3e50', 'marginBottom': 20}),
    
    html.Div(id='global-status', style={'marginBottom': 15, 'padding': '10px', 
                                        'backgroundColor': '#ecf0f1', 'borderRadius': '8px',
                                        'textAlign': 'center', 'fontSize': '14px'}),
    
    html.Div([
        # 左侧面板
        html.Div([
            html.H3("📂 数据导入", style={'color': '#34495e', 'marginTop': 0}),
            
            # Excel上传
            html.Div([
                html.H4("📁 上传Excel文件", style={'marginBottom': 10, 'color': '#27ae60'}),
                dcc.Upload(
                    id='upload-excel',
                    children=html.Div([
                        html.P("拖放或点击选择Excel文件", style={'margin': '5px 0'}),
                        html.Small("支持 .xlsx, .xls 格式", style={'color': '#7f8c8d'})
                    ]),
                    style={
                        'width': '100%', 'minHeight': '60px', 'lineHeight': '1.5',
                        'borderWidth': '2px', 'borderStyle': 'dashed', 'borderRadius': '8px',
                        'textAlign': 'center', 'margin': '5px 0', 'padding': '10px',
                        'backgroundColor': '#f9f9f9', 'cursor': 'pointer',
                        'borderColor': '#27ae60'
                    },
                    multiple=False
                ),
                html.Div(id='upload-status', style={'marginTop': 8, 'fontSize': '12px', 'color': 'green'})
            ], style={'marginBottom': 20, 'padding': '12px', 'backgroundColor': '#e8f8f5', 
                      'borderRadius': '10px'}),
            
            # Excel预览
            html.Div(id='excel-preview', style={'marginBottom': 15}),
            
            # 参数操作按钮
            html.Div([
                html.H4("⚙️ 参数操作", style={'marginBottom': 10}),
                html.Button("📥 应用Excel参数", id='apply-excel-btn', n_clicks=0,
                           style={'backgroundColor': '#27ae60', 'color': 'white', 
                                  'marginRight': '10px', 'padding': '8px 15px',
                                  'border': 'none', 'borderRadius': '5px', 'cursor': 'pointer'}),
                html.Button("🔄 重置默认参数", id='reset-default-btn', n_clicks=0,
                           style={'backgroundColor': '#e67e22', 'color': 'white',
                                  'padding': '8px 15px', 'border': 'none', 
                                  'borderRadius': '5px', 'cursor': 'pointer'})
            ], style={'marginBottom': 20, 'padding': '12px', 'backgroundColor': '#fef9e7',
                      'borderRadius': '10px'}),
            
            html.Hr(),
            
            # 参数滑块区域（包含所有均值和波动）
            html.H3("🔧 参数调整", style={'color': '#34495e'}),
            html.Div([
                # 收益
                html.H5("💰 收益", style={'marginTop': 10, 'color': '#2980b9'}),
                html.Label("收益均值 (万元):"),
                dcc.Slider(id='slider-收益均值', min=1000, max=4000, step=50, value=2500,
                          tooltip={"placement": "bottom", "always_visible": True}),
                html.Label("收益波动 (±%):"),
                dcc.Slider(id='slider-收益波动', min=0.1, max=0.8, step=0.05, value=0.5,
                          tooltip={"placement": "bottom", "always_visible": True}),
                
                # 研究阶段
                html.H5("🔬 研究阶段", style={'marginTop': 15, 'color': '#2980b9'}),
                html.Label("研究费用均值 (万元):"),
                dcc.Slider(id='slider-研究费用均值', min=40, max=120, step=5, value=80,
                          tooltip={"placement": "bottom", "always_visible": True}),
                html.Label("研究费用波动 (±%):"),
                dcc.Slider(id='slider-研究费用波动', min=0.1, max=0.5, step=0.05, value=0.25,
                          tooltip={"placement": "bottom", "always_visible": True}),
                html.Label("研究成功率均值:"),
                dcc.Slider(id='slider-研究成功率均值', min=0.3, max=0.9, step=0.05, value=0.6,
                          tooltip={"placement": "bottom", "always_visible": True}),
                html.Label("研究成功率波动 (±%):"),
                dcc.Slider(id='slider-研究成功率波动', min=0.05, max=0.3, step=0.05, value=0.15,
                          tooltip={"placement": "bottom", "always_visible": True}),
                
                # 工艺开发
                html.H5("🏭 工艺开发", style={'marginTop': 15, 'color': '#2980b9'}),
                html.Label("工艺开发费用均值 (万元):"),
                dcc.Slider(id='slider-工艺开发费用均值', min=200, max=500, step=10, value=300,
                          tooltip={"placement": "bottom", "always_visible": True}),
                html.Label("工艺开发费用波动 (±%):"),
                dcc.Slider(id='slider-工艺开发费用波动', min=0.1, max=0.5, step=0.05, value=0.25,
                          tooltip={"placement": "bottom", "always_visible": True}),
                
                # 市场开发
                html.H5("📊 市场开发", style={'marginTop': 15, 'color': '#2980b9'}),
                html.Label("市场开发费用均值 (万元):"),
                dcc.Slider(id='slider-市场开发费用均值', min=10, max=50, step=2, value=20,
                          tooltip={"placement": "bottom", "always_visible": True}),
                html.Label("市场开发费用波动 (±%):"),
                dcc.Slider(id='slider-市场开发费用波动', min=0.1, max=0.5, step=0.05, value=0.25,
                          tooltip={"placement": "bottom", "always_visible": True}),
                html.Label("市场开发成功率均值:"),
                dcc.Slider(id='slider-市场开发成功率均值', min=0.3, max=0.9, step=0.05, value=0.6,
                          tooltip={"placement": "bottom", "always_visible": True}),
                html.Label("市场开发成功率波动 (±%):"),
                dcc.Slider(id='slider-市场开发成功率波动', min=0.05, max=0.3, step=0.05, value=0.15,
                          tooltip={"placement": "bottom", "always_visible": True}),
                
                # 初步开发成本
                html.H5("🏗️ 初步开发", style={'marginTop': 15, 'color': '#2980b9'}),
                html.Label("初步开发成本均值 (万元):"),
                dcc.Slider(id='slider-初步开发成本均值', min=30, max=100, step=5, value=50,
                          tooltip={"placement": "bottom", "always_visible": True}),
                html.Label("初步开发成本波动 (±%):"),
                dcc.Slider(id='slider-初步开发成本波动', min=0.1, max=0.5, step=0.05, value=0.25,
                          tooltip={"placement": "bottom", "always_visible": True}),
                
                # 董事会
                html.H5("🏛️ 董事会决策", style={'marginTop': 15, 'color': '#2980b9'}),
                html.Label("董事会批准率均值:"),
                dcc.Slider(id='slider-董事会批准率均值', min=0.4, max=1.0, step=0.05, value=0.8,
                          tooltip={"placement": "bottom", "always_visible": True}),
                html.Label("董事会批准率波动 (±%):"),
                dcc.Slider(id='slider-董事会批准率波动', min=0.05, max=0.3, step=0.05, value=0.2,
                          tooltip={"placement": "bottom", "always_visible": True}),
                
                # 商业开发
                html.H5("💼 商业开发", style={'marginTop': 15, 'color': '#2980b9'}),
                html.Label("商业开发费均值 (万元):"),
                dcc.Slider(id='slider-商业开发费均值', min=50, max=200, step=10, value=100,
                          tooltip={"placement": "bottom", "always_visible": True}),
                html.Label("商业开发费波动 (±%):"),
                dcc.Slider(id='slider-商业开发费波动', min=0.1, max=0.5, step=0.05, value=0.25,
                          tooltip={"placement": "bottom", "always_visible": True}),
                html.Label("商业成功概率均值:"),
                dcc.Slider(id='slider-商业成功概率均值', min=0.4, max=1.0, step=0.05, value=0.8,
                          tooltip={"placement": "bottom", "always_visible": True}),
                html.Label("商业成功概率波动 (±%):"),
                dcc.Slider(id='slider-商业成功概率波动', min=0.05, max=0.3, step=0.05, value=0.2,
                          tooltip={"placement": "bottom", "always_visible": True}),
            ], style={'maxHeight': '600px', 'overflowY': 'auto'})
            
        ], style={'width': '45%', 'float': 'left', 'padding': '15px',
                  'backgroundColor': '#f8f9fa', 'borderRadius': '10px'}),
        
        # 右侧结果区
        html.Div([
            html.H3("📊 仿真结果", style={'color': '#34495e'}),
            
            html.Div([
                html.Button("▶ 开始仿真", id="run-btn", n_clicks=0,
                           style={'backgroundColor': '#3498db', 'color': 'white',
                                  'padding': '10px 25px', 'border': 'none',
                                  'borderRadius': '5px', 'cursor': 'pointer', 
                                  'fontSize': '16px', 'marginRight': '15px'}),
                html.Span(id='simulation-time', style={'color': '#7f8c8d', 'fontSize': '12px'})
            ], style={'marginBottom': 15}),
            
            dcc.Graph(id='histogram', style={'height': '350px'}),
            html.Div(id='stats-summary', style={'marginTop': 10}),
            
            html.Div([
                html.Div(id='success-rate', style={'width': '48%', 'display': 'inline-block'}),
                html.Div(id='quantile-table', style={'width': '48%', 'display': 'inline-block', 'marginLeft': '4%'})
            ])
        ], style={'width': '52%', 'float': 'right', 'padding': '15px'})
    ])
])

# ==================== 回调函数 ====================

# 上传Excel并预览
@app.callback(
    [Output('upload-status', 'children'),
     Output('excel-preview', 'children'),
     Output('global-status', 'children')],
    [Input('upload-excel', 'contents')]
)
def handle_excel_upload(contents):
    if contents is None:
        return "等待上传...", None, "✅ 就绪 | 使用默认参数"
    
    try:
        excel_file = parse_excel(contents)
        params = get_all_params_from_excel(excel_file)
        
        # 创建预览表格
        preview_data = [
            {'参数': '收益均值', 'Excel值': f"{params.get('收益均值', 0):.0f} 万元", '参数2': '收益波动', 'Excel值2': f"{params.get('收益波动', 0)*100:.0f}%"},
            {'参数': '研究费用均值', 'Excel值': f"{params.get('研究费用均值', 0):.0f} 万元", '参数2': '研究费用波动', 'Excel值2': f"{params.get('研究费用波动', 0)*100:.0f}%"},
            {'参数': '研究成功率均值', 'Excel值': f"{params.get('研究成功率均值', 0)*100:.0f}%", '参数2': '研究成功率波动', 'Excel值2': f"{params.get('研究成功率波动', 0)*100:.0f}%"},
            {'参数': '工艺开发费用均值', 'Excel值': f"{params.get('工艺开发费用均值', 0):.0f} 万元", '参数2': '工艺开发费用波动', 'Excel值2': f"{params.get('工艺开发费用波动', 0)*100:.0f}%"},
            {'参数': '市场开发费用均值', 'Excel值': f"{params.get('市场开发费用均值', 0):.0f} 万元", '参数2': '市场开发费用波动', 'Excel值2': f"{params.get('市场开发费用波动', 0)*100:.0f}%"},
            {'参数': '市场开发成功率均值', 'Excel值': f"{params.get('市场开发成功率均值', 0)*100:.0f}%", '参数2': '市场开发成功率波动', 'Excel值2': f"{params.get('市场开发成功率波动', 0)*100:.0f}%"},
            {'参数': '初步开发成本均值', 'Excel值': f"{params.get('初步开发成本均值', 0):.0f} 万元", '参数2': '初步开发成本波动', 'Excel值2': f"{params.get('初步开发成本波动', 0)*100:.0f}%"},
            {'参数': '董事会批准率均值', 'Excel值': f"{params.get('董事会批准率均值', 0)*100:.0f}%", '参数2': '董事会批准率波动', 'Excel值2': f"{params.get('董事会批准率波动', 0)*100:.0f}%"},
            {'参数': '商业开发费均值', 'Excel值': f"{params.get('商业开发费均值', 0):.0f} 万元", '参数2': '商业开发费波动', 'Excel值2': f"{params.get('商业开发费波动', 0)*100:.0f}%"},
            {'参数': '商业成功概率均值', 'Excel值': f"{params.get('商业成功概率均值', 0)*100:.0f}%", '参数2': '商业成功概率波动', 'Excel值2': f"{params.get('商业成功概率波动', 0)*100:.0f}%"},
        ]
        
        preview_table = dash_table.DataTable(
            data=preview_data,
            columns=[
                {"name": "参数名称", "id": "参数"},
                {"name": "Excel值", "id": "Excel值"},
                {"name": "参数名称", "id": "参数2"},
                {"name": "Excel值", "id": "Excel值2"}
            ],
            style_table={'overflowX': 'auto'},
            style_cell={'textAlign': 'left', 'padding': '6px', 'fontSize': '12px'},
            style_header={'backgroundColor': '#27ae60', 'color': 'white', 'fontWeight': 'bold'}
        )
        
        return f"✅ 成功加载 {len(params)} 个参数", preview_table, f"📁 已加载Excel参数，点击「应用Excel参数」生效"
        
    except Exception as e:
        return f"❌ 解析失败: {str(e)[:80]}", None, "⚠️ Excel解析失败，使用默认参数"

# 应用Excel参数（包含所有均值和波动）
@app.callback(
    [Output('slider-收益均值', 'value'),
     Output('slider-收益波动', 'value'),
     Output('slider-研究费用均值', 'value'),
     Output('slider-研究费用波动', 'value'),
     Output('slider-研究成功率均值', 'value'),
     Output('slider-研究成功率波动', 'value'),
     Output('slider-工艺开发费用均值', 'value'),
     Output('slider-工艺开发费用波动', 'value'),
     Output('slider-市场开发费用均值', 'value'),
     Output('slider-市场开发费用波动', 'value'),
     Output('slider-市场开发成功率均值', 'value'),
     Output('slider-市场开发成功率波动', 'value'),
     Output('slider-初步开发成本均值', 'value'),
     Output('slider-初步开发成本波动', 'value'),
     Output('slider-董事会批准率均值', 'value'),
     Output('slider-董事会批准率波动', 'value'),
     Output('slider-商业开发费均值', 'value'),
     Output('slider-商业开发费波动', 'value'),
     Output('slider-商业成功概率均值', 'value'),
     Output('slider-商业成功概率波动', 'value')],
    [Input('apply-excel-btn', 'n_clicks'),
     Input('reset-default-btn', 'n_clicks')],
    [State('upload-excel', 'contents')]
)
def apply_or_reset_params(apply_clicks, reset_clicks, contents):
    ctx = dash.callback_context
    if not ctx.triggered:
        return [DEFAULT_PARAMS[name] for name in DEFAULT_PARAMS.keys()]
    
    trigger_id = ctx.triggered[0]['prop_id'].split('.')[0]
    
    if trigger_id == 'reset-default-btn':
        return [DEFAULT_PARAMS[name] for name in DEFAULT_PARAMS.keys()]
    
    elif trigger_id == 'apply-excel-btn' and contents:
        try:
            excel_file = parse_excel(contents)
            params = get_all_params_from_excel(excel_file)
            return [params.get(name, DEFAULT_PARAMS[name]) for name in DEFAULT_PARAMS.keys()]
        except Exception as e:
            print(f"应用参数失败: {e}")
            return [DEFAULT_PARAMS[name] for name in DEFAULT_PARAMS.keys()]
    
    return [DEFAULT_PARAMS[name] for name in DEFAULT_PARAMS.keys()]

# 仿真回调
@app.callback(
    [Output('histogram', 'figure'),
     Output('stats-summary', 'children'),
     Output('success-rate', 'children'),
     Output('quantile-table', 'children'),
     Output('simulation-time', 'children')],
    [Input('run-btn', 'n_clicks')],
    [State(f'slider-{name}', 'value') for name in DEFAULT_PARAMS.keys()]
)
def run_simulation_callback(n_clicks, *param_values):
    if n_clicks == 0:
        fig = go.Figure()
        fig.update_layout(title="点击「开始仿真」按钮运行分析")
        return fig, "等待点击开始仿真", "等待运行", "等待运行", "未运行"
    
    start_time = datetime.now()
    
    params = {}
    for i, name in enumerate(DEFAULT_PARAMS.keys()):
        params[name] = param_values[i]
    
    npv_values, 成功数, 总次数 = run_full_simulation(params, n_simulations=3000)
    
    elapsed = (datetime.now() - start_time).total_seconds()
    
    # 直方图
    fig = go.Figure()
    fig.add_trace(go.Histogram(
        x=npv_values, nbinsx=50, name='NPV分布',
        marker_color='#3498db', opacity=0.7,
        hovertemplate='NPV: %{x:.0f} 万元<br>频数: %{y}<extra></extra>'
    ))
    
    mean_val = np.mean(npv_values)
    median_val = np.median(npv_values)
    
    fig.add_vline(x=mean_val, line_dash="dash", line_color="red",
                  annotation_text=f"均值: {mean_val:.0f}", annotation_position="top")
    fig.add_vline(x=median_val, line_dash="dot", line_color="green",
                  annotation_text=f"中位数: {median_val:.0f}", annotation_position="bottom")
    fig.add_vline(x=0, line_dash="solid", line_color="black", line_width=1.5)
    
    fig.update_layout(
        title="项目净现值 (NPV) 分布直方图",
        xaxis_title="净现值 (万元)",
        yaxis_title="频数",
        template="plotly_white",
        bargap=0.05
    )
    
    positive_prob = np.mean(npv_values > 0) * 100
    stats = html.Div([
        html.H4("📊 统计摘要", style={'marginBottom': 8}),
        html.Div(f"仿真次数: {len(npv_values)}"),
        html.Div(f"均值: {mean_val:.0f} 万元"),
        html.Div(f"中位数: {median_val:.0f} 万元"),
        html.Div(f"标准差: {np.std(npv_values):.0f} 万元"),
        html.Div(f"盈利概率: {positive_prob:.1f}%")
    ], style={'padding': '10px', 'backgroundColor': '#ecf0f1', 'borderRadius': '8px'})
    
    最终成功率 = (成功数 / 总次数) * 100
    success_info = html.Div([
        html.H4("🎯 项目整体成功率", style={'marginBottom': 8}),
        html.H2(f"{最终成功率:.1f}%", style={'color': '#27ae60', 'margin': '0'}),
        html.P(f"成功案例: {成功数} / {总次数}", style={'fontSize': '12px'})
    ], style={'padding': '10px', 'backgroundColor': '#d5f5e3', 'borderRadius': '8px', 'textAlign': 'center'})
    
    quantiles = [0.05, 0.25, 0.5, 0.75, 0.95]
    quantile_values = [np.percentile(npv_values, q*100) for q in quantiles]
    
    df_quantile = pd.DataFrame({
        "分位数": ["VaR 5%", "下四分位", "中位数", "上四分位", "CVaR 95%"],
        "NPV (万元)": [f"{v:.0f}" for v in quantile_values]
    })
    
    quantile_table = html.Div([
        html.H4("📈 风险分析", style={'marginBottom': 8}),
        dash_table.DataTable(
            data=df_quantile.to_dict('records'),
            columns=[{"name": i, "id": i} for i in df_quantile.columns],
            style_cell={'textAlign': 'center', 'padding': '4px', 'fontSize': '12px'},
            style_header={'backgroundColor': '#3498db', 'color': 'white'}
        )
    ], style={'padding': '10px', 'backgroundColor': '#ecf0f1', 'borderRadius': '8px'})
    
    return fig, stats, success_info, quantile_table, f"⏱️ 仿真耗时: {elapsed:.2f} 秒"

if __name__ == "__main__":
    app.run(debug=False, host='0.0.0.0', port=int(os.environ.get('PORT', 8050)))

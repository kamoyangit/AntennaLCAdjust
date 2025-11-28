import streamlit as st
import numpy as np
import matplotlib.pyplot as plt

# ==========================================
# 計算・描画用ヘルパー関数
# ==========================================

def z_to_gamma(z, z0=50):
    """ インピーダンスZを反射係数Gammaに変換 (配列対応) """
    with np.errstate(divide='ignore', invalid='ignore'):
        gamma = (z - z0) / (z + z0)
    return gamma

def draw_smith_chart_background(ax):
    """ スミスチャートの背景を描画 """
    # 単位円
    theta = np.linspace(0, 2*np.pi, 200)
    ax.plot(np.cos(theta), np.sin(theta), color='k', linewidth=2)
    ax.plot([-1, 1], [0, 0], color='k', linewidth=1)

    # 等抵抗円
    r_values = [0.2, 0.5, 1.0, 2.0, 5.0]
    for r in r_values:
        center_x = r / (1 + r)
        radius = 1 / (1 + r)
        circle = plt.Circle((center_x, 0), radius, color='gray', linestyle=':', fill=False, alpha=0.5)
        ax.add_artist(circle)
        # テキスト位置調整
        ax.text(center_x + radius, 0.02, f'{r}', fontsize=8, color='gray', ha='center')

    # 等リアクタンス円
    x_values = [0.2, 0.5, 1.0, 2.0, 5.0]
    r_sweep = np.linspace(0, 1000, 300)
    for x in x_values:
        # +jX
        z_arc = r_sweep + 1j * x
        g_arc = z_to_gamma(z_arc)
        ax.plot(g_arc.real, g_arc.imag, color='gray', linestyle=':', alpha=0.5)
        ax.text(g_arc.real[0], g_arc.imag[0]+0.02, f'j{x}', fontsize=8, color='gray')
        
        # -jX
        z_arc_neg = r_sweep - 1j * x
        g_arc_neg = z_to_gamma(z_arc_neg)
        ax.plot(g_arc_neg.real, g_arc_neg.imag, color='gray', linestyle=':', alpha=0.5)
        ax.text(g_arc_neg.real[0], g_arc_neg.imag[0]-0.05, f'-j{x}', fontsize=8, color='gray')

# ==========================================
# メインアプリケーションロジック
# ==========================================

def main():
    st.set_page_config(page_title="CL Tuner Simulator", layout="wide")
    st.title("CL Tuner Simulator (Series C -> Shunt L)")

    # --- サイドバー：入力パラメータ ---
    st.sidebar.header("パラメータ設定")
    
    # 数値入力 (TkinterのEntry相当)
    f_mhz = st.sidebar.number_input("周波数 F (MHz)", value=40.68, step=0.01, format="%.2f")
    p_watts = st.sidebar.number_input("入力電力 P (W)", value=1000.0, step=10.0, format="%.1f")
    c_pf = st.sidebar.number_input("直列 C (pF)", value=470.0, step=1.0, format="%.1f")
    l_uh = st.sidebar.number_input("並列 L (uH)", value=0.037, step=0.001, format="%.4f")
    r_load = st.sidebar.number_input("負荷抵抗 R (Ω)", value=3.0, step=0.1, format="%.1f")
    x_load = st.sidebar.number_input("負荷リアクタンス X (Ω)", value=0.0, step=0.1, format="%.1f")

    # --- 計算処理 ---
    try:
        z0 = 50.0
        omega = 2 * np.pi * f_mhz * 1e6
        
        # 安全策: ゼロ除算防止
        if c_pf < 1e-9: c_pf = 1e-9
        if l_uh < 1e-9: l_uh = 1e-9
        if r_load < 0.1: r_load = 0.1

        # 1. インピーダンス変換計算
        # Step 0: Load
        z_load = complex(r_load, x_load)
        
        # Step 1: Series C
        C_val = c_pf * 1e-12
        Xc_val = -1 / (omega * C_val)
        z_mid = z_load + 1j * Xc_val
        
        # Step 2: Shunt L
        L_val = l_uh * 1e-6
        Bl_val = -1 / (omega * L_val)
        
        y_mid = 1 / z_mid
        y_in = y_mid + 1j * Bl_val
        z_in = 1 / y_in
        
        # 2. ストレス計算
        # [直列 C]
        i_load_rms = np.sqrt(p_watts / r_load)
        i_c_rms = i_load_rms
        v_c_rms = i_c_rms * abs(Xc_val)
        v_c_peak = v_c_rms * np.sqrt(2)
        
        # [並列 L]
        v_branch_rms = i_load_rms * abs(z_mid)
        v_l_rms = v_branch_rms
        v_l_peak = v_l_rms * np.sqrt(2)
        
        Xl_val = omega * L_val
        i_l_rms = v_l_rms / Xl_val

        # VSWR計算
        gamma = z_to_gamma(z_in, z0)
        rho = abs(gamma)
        vswr = (1 + rho) / (1 - rho) if rho < 1 else 999.9

        # --- 表示レイアウト ---
        col_res, col_plot = st.columns([1, 1.5])

        with col_res:
            st.subheader("計算結果")
            
            st.markdown("### インピーダンス & VSWR")
            st.info(
                f"**Z_load**: {z_load.real:.1f}{z_load.imag:+.1f}j Ω\n\n"
                f"**Z_in**  : {z_in.real:.1f}{z_in.imag:+.1f}j Ω\n\n"
                f"**VSWR**  : {vswr:.3f}"
            )

            st.markdown(f"### 素子ストレス (@{p_watts}W)")
            
            # データを整理して表示
            stress_data = {
                "Component": [f"Series C ({c_pf}pF)", f"Shunt L ({l_uh}uH)"],
                "V_peak (V)": [f"{v_c_peak:.1f}", f"{v_l_peak:.1f}"],
                "I_rms (A)": [f"{i_c_rms:.2f}", f"{i_l_rms:.2f}"]
            }
            st.table(stress_data)

        with col_plot:
            st.subheader("スミスチャート")
            
            # グラフ描画
            fig, ax = plt.subplots(figsize=(6, 6))
            draw_smith_chart_background(ax)

            # --- 軌跡計算 ---
            steps = 100
            
            # Path 1: Series C
            xc_sweep = np.linspace(0, Xc_val, steps)
            path1_z = z_load + 1j * xc_sweep
            path1_g = z_to_gamma(path1_z, z0)
            
            # Path 2: Shunt L
            bl_sweep = np.linspace(0, Bl_val, steps)
            path2_y = (1 / z_mid) + 1j * bl_sweep
            path2_z = 1 / path2_y
            path2_g = z_to_gamma(path2_z, z0)
            
            # ポイント
            g_load = z_to_gamma(z_load, z0)
            g_mid = z_to_gamma(z_mid, z0)
            g_in = z_to_gamma(z_in, z0)

            # プロット
            ax.plot(path1_g.real, path1_g.imag, 'b-', label='Series C', alpha=0.8, linewidth=2)
            ax.plot(path2_g.real, path2_g.imag, 'g-', label='Shunt L', alpha=0.8, linewidth=2)
            
            ax.plot(g_load.real, g_load.imag, 'ro', label='Load', zorder=5, markersize=6)
            ax.plot(g_mid.real, g_mid.imag, 'bx', label='Mid', zorder=5, markersize=6)
            ax.plot(g_in.real, g_in.imag, 'go', label='Input', zorder=5, markersize=6)
            
            ax.plot(0, 0, 'k+', markersize=10)

            ax.set_title(f"Impedance Locus (F={f_mhz}MHz)")
            ax.set_aspect('equal')
            ax.set_xlim(-1.1, 1.1)
            ax.set_ylim(-1.1, 1.1)
            ax.legend(loc='upper right', fontsize='small')
            
            # StreamlitでmatplotlibのFigureを表示
            st.pyplot(fig)

    except Exception as e:
        st.error(f"計算エラーが発生しました: {e}")

if __name__ == "__main__":
    main()
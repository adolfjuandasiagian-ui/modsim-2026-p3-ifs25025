import streamlit as st
import simpy
import random
import numpy as np
from datetime import datetime, timedelta
import pandas as pd
from dataclasses import dataclass
import plotly.express as px
import plotly.graph_objects as go

# ============================
# KONFIGURASI SIMULASI
# ============================
@dataclass
class Config:
    NUM_MEJA: int = 60
    STAF_LAUK: int = 2
    STAF_ANGKAT: int = 2
    STAF_NASI: int = 3
    LAUK_TIME: tuple = (0.5, 1.0)
    ANGKAT_TIME: tuple = (0.3, 1.0)
    NASI_TIME: tuple = (0.5, 1.0)
    BATCH_MIN: int = 4
    BATCH_MAX: int = 7
    START_HOUR: int = 7
    START_MINUTE: int = 0

# ============================
# MODEL SIMULASI
# ============================
class PiketMakanDES:
    def __init__(self, config: Config):
        self.config = config
        self.env = simpy.Environment()
        self.res_lauk = simpy.Resource(self.env, capacity=config.STAF_LAUK)
        self.res_angkat = simpy.Resource(self.env, capacity=config.STAF_ANGKAT)
        self.res_nasi = simpy.Resource(self.env, capacity=config.STAF_NASI)
        self.siap_angkat = simpy.Store(self.env)
        self.siap_nasi = simpy.Store(self.env)
        self.statistics = []
        self.start_time = datetime(2026, 1, 1, config.START_HOUR, config.START_MINUTE)

    def waktu_ke_jam(self, menit: float):
        return self.start_time + timedelta(minutes=menit)

    def proses_ompreng(self, id_meja):
        t_datang = self.env.now
        # Tahap 1: Lauk
        with self.res_lauk.request() as req:
            yield req
            t_mulai = self.env.now
            yield self.env.timeout(random.uniform(*self.config.LAUK_TIME))
            t_selesai = self.env.now
            self.statistics.append({
                'id': id_meja, 'tahap': '1. Isi Lauk', 
                'mulai': t_mulai, 'selesai': t_selesai, 
                'tunggu': t_mulai - t_datang, 'durasi': t_selesai - t_mulai
            })
        yield self.siap_angkat.put(id_meja)

    def proses_pengangkatan(self):
        ompreng_terangkat = 0
        while ompreng_terangkat < self.config.NUM_MEJA:
            batch_size = random.randint(self.config.BATCH_MIN, self.config.BATCH_MAX)
            sisa_meja = self.config.NUM_MEJA - ompreng_terangkat
            current_batch_target = min(batch_size, sisa_meja)
            
            batch_items = []
            for _ in range(current_batch_target):
                item = yield self.siap_angkat.get()
                batch_items.append(item)
            
            t_mulai = self.env.now
            with self.res_angkat.request() as req:
                yield req
                yield self.env.timeout(random.uniform(*self.config.ANGKAT_TIME))
                t_selesai = self.env.now
                for item in batch_items:
                    self.statistics.append({
                        'id': item, 'tahap': '2. Angkat ke Meja', 
                        'mulai': t_mulai, 'selesai': t_selesai, 
                        'tunggu': 0, 'durasi': t_selesai - t_mulai
                    })
                    yield self.siap_nasi.put(item)
                    ompreng_terangkat += 1

    def proses_isi_nasi(self):
        ompreng_selesai = 0
        while ompreng_selesai < self.config.NUM_MEJA:
            id_meja = yield self.siap_nasi.get()
            t_datang = self.env.now
            with self.res_nasi.request() as req:
                yield req
                t_mulai = self.env.now
                yield self.env.timeout(random.uniform(*self.config.NASI_TIME))
                t_selesai = self.env.now
                self.statistics.append({
                    'id': id_meja, 'tahap': '3. Isi Nasi', 
                    'mulai': t_mulai, 'selesai': t_selesai, 
                    'tunggu': t_mulai - t_datang, 'durasi': t_selesai - t_mulai
                })
                ompreng_selesai += 1

# ============================
# FUNGSI RESET & UI
# ============================
def reset_simulation():
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.rerun()

def main():
    st.set_page_config(page_title="Simulasi Piket IT Del", layout="wide")
    st.title("🍽️ Sistem Piket Mahasiswa IT Del")

    if 'hasil_df' not in st.session_state:
        st.session_state.hasil_df = None

    with st.sidebar:
        st.header("⚙️ Konfigurasi Petugas")
        p_lauk = st.slider("Petugas Lauk", 1, 5, 2)
        p_angkat = st.slider("Petugas Angkat", 1, 5, 2)
        p_nasi = 7 - (p_lauk + p_angkat)
        st.info(f"Petugas Nasi Otomatis: {p_nasi}")
        
        st.header("⏳ Waktu Layanan (Menit)")
        min_lauk = st.slider("Min Lauk", 0.1, 5.0, 0.5, step=0.1)
        max_lauk = st.slider("Max Lauk", min_lauk, 10.0, 1.0, step=0.1)
        
        min_angkat = st.slider("Min Angkat", 0.1, 5.0, 0.3, step=0.1)
        max_angkat = st.slider("Max Angkat", min_angkat, 10.0, 1.0, step=0.1)
        
        min_nasi = st.slider("Min Nasi", 0.1, 5.0, 0.5, step=0.1)
        max_nasi = st.slider("Max Nasi", min_nasi, 10.0, 1.0, step=0.1)

        st.header("📦 Parameter")
        num_meja = st.number_input("Jumlah Meja", 10, 200, 60)

        col_btn1, col_btn2 = st.columns(2)
        with col_btn1:
            run_btn = st.button("🚀 Jalankan", type="primary", use_container_width=True)
        with col_btn2:
            st.button("🔄 Reset", on_click=reset_simulation, use_container_width=True)

    if run_btn:
        if p_nasi <= 0:
            st.error("Jumlah petugas Lauk & Angkat terlalu banyak!")
        else:
            conf = Config(
                NUM_MEJA=num_meja, STAF_LAUK=p_lauk, STAF_ANGKAT=p_angkat, STAF_NASI=p_nasi,
                LAUK_TIME=(min_lauk, max_lauk), ANGKAT_TIME=(min_angkat, max_angkat), NASI_TIME=(min_nasi, max_nasi)
            )
            model = PiketMakanDES(conf)
            for i in range(1, conf.NUM_MEJA + 1):
                model.env.process(model.proses_ompreng(i))
            model.env.process(model.proses_pengangkatan())
            model.env.process(model.proses_isi_nasi())
            model.env.run(until=2000)
            
            st.session_state.hasil_df = pd.DataFrame(model.statistics)
            st.session_state.model_ref = model

    # --- BAGIAN HASIL (DIAMBIL DARI STRUKTUR APP.PY) ---
    if st.session_state.hasil_df is not None:
        df = st.session_state.hasil_df
        model = st.session_state.model_ref
        
        # 1. Ringkasan Statistik Utama
        st.subheader("📊 Ringkasan Statistik")
        total_durasi = df['selesai'].max()
        jam_selesai = model.waktu_ke_jam(total_durasi)
        avg_wait = df['tunggu'].mean()
        max_wait = df['tunggu'].max()

        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Total Waktu", f"{total_durasi:.2f} m")
        col2.metric("Jam Selesai", jam_selesai.strftime("%H:%M:%S"))
        col3.metric("Rerata Tunggu", f"{avg_wait:.2f} m")
        col4.metric("Tunggu Terlama", f"{max_wait:.2f} m")

        # 

        # 2. Tabs Visualisasi
        tab1, tab2, tab3 = st.tabs(["📈 Visualisasi Utama", "📋 Tabel Data", "🔬 Analisis Detail"])
        
        with tab1:
            st.write("### Timeline Aktivitas")
            fig = px.timeline(df, x_start=df['mulai'].apply(model.waktu_ke_jam), 
                              x_end=df['selesai'].apply(model.waktu_ke_jam), 
                              y='tahap', color='tahap', template="plotly_white")
            fig.update_yaxes(autorange="reversed")
            st.plotly_chart(fig, use_container_width=True)

            col_a, col_b = st.columns(2)
            with col_a:
                st.write("### Distribusi Waktu Tunggu")
                fig_hist = px.histogram(df[df['tunggu'] > 0], x='tunggu', color='tahap', barmode='overlay')
                st.plotly_chart(fig_hist, use_container_width=True)
            with col_b:
                st.write("### Komposisi Durasi Layanan")
                fig_pie = px.pie(df, values='durasi', names='tahap', hole=0.4)
                st.plotly_chart(fig_pie, use_container_width=True)

        with tab2:
            st.write("### Log Lengkap Simulasi")
            df_view = df.copy()
            df_view['mulai'] = df_view['mulai'].apply(lambda x: model.waktu_ke_jam(x).strftime("%H:%M:%S"))
            df_view['selesai'] = df_view['selesai'].apply(lambda x: model.waktu_ke_jam(x).strftime("%H:%M:%S"))
            st.dataframe(df_view, use_container_width=True)
            
            # Tombol Download
            csv = df.to_csv(index=False).encode('utf-8')
            st.download_button("📥 Download Data Simulasi (CSV)", data=csv, 
                               file_name=f"simulasi_piket_{datetime.now().strftime('%Y%m%d')}.csv")

        with tab3:
            st.write("### Analisis Per Tahap")
            summary = df.groupby('tahap').agg({
                'durasi': ['mean', 'min', 'max'],
                'tunggu': ['mean', 'max']
            }).round(2)
            st.table(summary)

    else:
        st.info("Silakan atur parameter dan klik tombol **Jalankan** untuk memulai.")

if __name__ == "__main__":
    main()
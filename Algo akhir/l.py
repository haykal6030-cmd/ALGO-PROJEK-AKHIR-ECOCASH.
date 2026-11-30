import hashlib
import os
import warnings
from datetime import date, datetime, timedelta

import pandas as pd
import psycopg2
import psycopg2.extras

# pandas menyarankan SQLAlchemy untuk read_sql; koneksi psycopg2 tetap berfungsi
warnings.filterwarnings("ignore", message=".*pandas only supports SQLAlchemy.*")

LEBAR = 50
GARIS = "-" * LEBAR
GARIS_TEBAL = "=" * LEBAR
JUMLAH_PERINGKAT = 10
ROLE_ADMIN = 1          # sesuai tabel role: 1 = Admin
ROLE_NASABAH = 2        # sesuai tabel role: 2 = Nasabah


# ====================== 3.1 KONEKSI DATABASE ======================
def connectDB():
    """Membuka koneksi ke PostgreSQL; mengembalikan conn, atau None jika gagal."""
    try:
        conn = psycopg2.connect(
            host="localhost",
            port=5432,
            user="postgres",
            password="Kal160207",
            dbname="algo_akhir"
        )
        print("Berhasil terhubung ke PostgreSQL!")
        return conn
    except Exception as error:
        print("Koneksi database gagal:", error)
        return None


def enkripsi(teks):
    """Mengubah password menjadi hash SHA-256 agar tidak tersimpan apa adanya."""
    return hashlib.sha256(teks.encode("utf-8")).hexdigest()


# ====================== 3.2 FUNGSI BANTU DAN VALIDASI INPUT ====================
def ambil_satu(conn, sql, params=None):
    """Menjalankan SELECT dan mengembalikan satu baris (dict) atau None."""
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(sql, params)
        return cur.fetchone()


def ambil_semua(conn, sql, params=None):
    """Menjalankan SELECT dan mengembalikan semua baris (list of dict)."""
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def rupiah(nilai):
    """Contoh: 281250 -> 'Rp 281.250'."""
    return "Rp " + f"{int(nilai):,}".replace(",", ".")


def buat_id(conn, tabel, kolom):
    """Membuat id (integer) berikutnya: nilai terbesar saat ini + 1."""
    baris = ambil_satu(conn, f"SELECT COALESCE(MAX({kolom}), 0) + 1 AS berikutnya FROM {tabel}")
    return baris["berikutnya"]


def minta_teks(pesan):
    """Meminta teks yang tidak boleh kosong."""
    while True:
        teks = input(pesan).strip()
        if teks:
            return teks
        print("Input tidak boleh kosong.")


def minta_pilihan(pesan, valid):
    """Meminta pilihan menu sampai sesuai dengan daftar pilihan yang valid."""
    while True:
        pilihan = input(pesan).strip()
        if pilihan in valid:
            return pilihan
        print("Pilihan tidak tersedia, coba lagi.")


def minta_angka(pesan, jenis=float):
    """Meminta angka lebih dari 0 (bilangan bulat atau desimal)."""
    while True:
        teks = input(pesan).strip().replace(",", ".")
        try:
            angka = jenis(teks)
        except ValueError:
            print("Masukkan angka yang valid.")
            continue
        if angka > 0:
            return angka
        print("Angka harus lebih dari 0.")


def minta_tanggal(pesan, format_tanggal="%Y-%m-%d", boleh_kosong=False):
    """Meminta tanggal; formatnya bisa harian, bulanan (%Y-%m), atau tahunan (%Y)."""
    while True:
        teks = input(pesan).strip()
        if teks == "" and boleh_kosong:
            return date.today()
        try:
            return datetime.strptime(teks, format_tanggal).date()
        except ValueError:
            print("Format tidak valid, ikuti contoh yang tertera.")


def bersihkan_layar():
    """Membersihkan layar console agar tampilan menu selalu rapi."""
    os.system("cls" if os.name == "nt" else "clear")


def jeda():
    """Menahan layar supaya hasil perintah sempat dibaca sebelum kembali ke menu."""
    input("\nTekan Enter untuk melanjutkan...")


def halaman(judul):
    """Membersihkan layar lalu menampilkan judul halaman dengan format seragam."""
    bersihkan_layar()
    print(GARIS_TEBAL)
    print(judul.center(LEBAR))
    print(GARIS_TEBAL)


def tampil_menu(judul, pilihan, keterangan=""):
    """Menampilkan menu seragam dari daftar (kode, teks) lalu meminta pilihan."""
    print(GARIS_TEBAL)
    print(judul.center(LEBAR))
    if keterangan:
        print(keterangan.center(LEBAR))
    print(GARIS_TEBAL)
    for kode, teks in pilihan:
        print(f"  [{kode}] {teks}")
    print(GARIS)
    return minta_pilihan("Pilih menu : ", [kode for kode, _ in pilihan])


# ====================== 3.3 REGISTRASI DAN LOGIN ===============================
def registrasi(conn):
    halaman("REGISTRASI NASABAH")
    nama = minta_teks("Nama lengkap : ")
    while True:
        username = minta_teks("Username     : ").lower()
        if ambil_satu(conn, "SELECT 1 FROM users WHERE username = %s", (username,)):
            print("Username sudah dipakai, gunakan yang lain.")
        else:
            break
    while True:
        password = minta_teks("Password (min. 4 karakter) : ")
        if len(password) >= 4:
            break
        print("Password minimal 4 karakter.")
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO users (id_users, nama, username, password, saldo, id_role) "
                "VALUES (%s, %s, %s, %s, 0, %s)",
                (buat_id(conn, "users", "id_users"), nama, username,
                 enkripsi(password), ROLE_NASABAH))
        conn.commit()
        print("Registrasi berhasil. Silakan login.")
    except Exception as e:
        conn.rollback()
        print("Registrasi gagal:", e)


def login(conn):
    """Mengembalikan data pengguna jika username dan password cocok, selain itu None."""
    halaman("LOGIN")
    username = minta_teks("Username : ").lower()
    password = minta_teks("Password : ")
    pengguna = ambil_satu(conn, "SELECT * FROM users WHERE username = %s", (username,))
    # password di database boleh berupa teks biasa (data awal, mis. admin123)
    # atau hash SHA-256 (akun yang didaftarkan lewat program)
    if pengguna and pengguna["password"] in (password, enkripsi(password)):
        return pengguna
    print("Username atau password salah.")
    return None


# ====================== 3.4 PENGELOLAAN JENIS DAN HARGA SAMPAH =================
def tampil_sampah(conn):
    print(f"\n{'Kode':<6}{'Jenis Sampah':<22}{'Harga/kg':>12}")
    print(GARIS)
    for s in ambil_semua(conn, "SELECT * FROM sampah ORDER BY id_sampah"):
        harga = rupiah(s["harga_per_kg"])
        print(f"{s['id_sampah']:<6}{s['nama_sampah']:<22}{harga:>12}")


def cari_sampah(conn, kode):
    return ambil_satu(conn, "SELECT * FROM sampah WHERE id_sampah = %s", (kode,))


def tambah_sampah(conn):
    nama = minta_teks("Nama jenis sampah : ")
    if ambil_satu(conn, "SELECT 1 FROM sampah WHERE LOWER(nama_sampah) = LOWER(%s)", (nama,)):
        print("Jenis sampah tersebut sudah ada.")
        return
    harga = minta_angka("Harga per kg (Rp) : ", int)
    kode = buat_id(conn, "sampah", "id_sampah")
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO sampah (id_sampah, nama_sampah, harga_per_kg) VALUES (%s, %s, %s)",
                (kode, nama, harga))
        conn.commit()
        print(f"Jenis sampah ditambahkan dengan kode {kode}.")
    except Exception as e:
        conn.rollback()
        print("Gagal menambah jenis sampah:", e)


def ubah_harga(conn):
    sampah = cari_sampah(conn, minta_angka("Kode sampah : ", int))
    if not sampah:
        print("Kode sampah tidak ditemukan.")
        return
    harga_baru = minta_angka("Harga baru per kg (Rp) : ", int)
    try:
        with conn.cursor() as cur:
            cur.execute("UPDATE sampah SET harga_per_kg = %s WHERE id_sampah = %s",
                        (harga_baru, sampah["id_sampah"]))
        conn.commit()
        print(f"Harga {sampah['nama_sampah']} diubah menjadi {rupiah(harga_baru)}/kg.")
    except Exception as e:
        conn.rollback()
        print("Gagal mengubah harga:", e)


def hapus_sampah(conn):
    sampah = cari_sampah(conn, minta_angka("Kode sampah : ", int))
    if not sampah:
        print("Kode sampah tidak ditemukan.")
        return
    if ambil_satu(conn, "SELECT 1 FROM setoran WHERE id_sampah = %s LIMIT 1",
                  (sampah["id_sampah"],)):
        print("Jenis sampah sudah pernah disetor sehingga tidak dapat dihapus.")
        return
    if minta_pilihan(f"Hapus {sampah['nama_sampah']}? (y/n) : ", ("y", "n")) == "y":
        try:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM sampah WHERE id_sampah = %s", (sampah["id_sampah"],))
            conn.commit()
            print("Jenis sampah dihapus.")
        except Exception as e:
            conn.rollback()
            print("Gagal menghapus:", e)


def kelola_sampah(conn):
    while True:
        bersihkan_layar()
        tampil_sampah(conn)
        print()
        pilihan = tampil_menu("KELOLA JENIS & HARGA SAMPAH", [
            ("1", "Tambah Jenis Sampah"),
            ("2", "Ubah Harga"),
            ("3", "Hapus Jenis Sampah"),
            ("0", "Kembali"),
        ])
        if pilihan == "0":
            return
        print()
        if pilihan == "1":
            tambah_sampah(conn)
        elif pilihan == "2":
            ubah_harga(conn)
        else:
            hapus_sampah(conn)
        jeda()


# ====================== 3.5 SETOR SAMPAH =======================================
def setor_sampah(conn):
    halaman("SETOR SAMPAH")
    username = minta_teks("Username nasabah : ").lower()
    nasabah = ambil_satu(
        conn, "SELECT * FROM users WHERE username = %s AND id_role = %s",
        (username, ROLE_NASABAH))
    if not nasabah:
        print("Nasabah tidak ditemukan.")
        return
    tampil_sampah(conn)
    sampah = cari_sampah(conn, minta_angka("Kode sampah : ", int))
    if not sampah:
        print("Kode sampah tidak ditemukan.")
        return
    berat = minta_angka("Berat (kg) : ", float)
    tanggal = minta_tanggal("Tanggal YYYY-MM-DD (Enter = hari ini) : ", boleh_kosong=True)

    nilai = int(round(berat * sampah["harga_per_kg"]))
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO setoran (id_setoran, tanggal, berat_kg, total_nilai, "
                "id_users, id_sampah) VALUES (%s, %s, %s, %s, %s, %s)",
                (buat_id(conn, "setoran", "id_setoran"), tanggal, berat, nilai,
                 nasabah["id_users"], sampah["id_sampah"]))
            cur.execute("UPDATE users SET saldo = saldo + %s WHERE id_users = %s",
                        (nilai, nasabah["id_users"]))
        conn.commit()   # setoran dan saldo disimpan bersamaan
    except Exception as e:
        conn.rollback()
        print("Setoran gagal disimpan:", e)
        return
    saldo = ambil_satu(conn, "SELECT saldo FROM users WHERE id_users = %s",
                       (nasabah["id_users"],))["saldo"]
    print(GARIS)
    print(f"Nasabah         : {nasabah['nama']}")
    print(f"Jenis sampah    : {sampah['nama_sampah']} ({berat:g} kg)")
    print(f"Nilai setoran   : {rupiah(nilai)}")
    print(f"Saldo terbaru   : {rupiah(saldo)}")


# ====================== 3.6 SALDO, RIWAYAT, DAN PENARIKAN ======================
def cek_saldo(pengguna):
    print(f"\nSaldo {pengguna['nama']} : {rupiah(pengguna['saldo'])}")


def riwayat_transaksi(conn, pengguna):
    """Menggabungkan setoran dan penarikan pengguna, diurutkan dari tanggal terlama."""
    df = pd.read_sql_query("""
        SELECT s.tanggal, 1 AS urutan, s.id_setoran AS kode,
               sp.nama_sampah::varchar AS jenis,
               s.berat_kg::float AS berat, s.total_nilai AS jumlah
        FROM setoran s JOIN sampah sp ON sp.id_sampah = s.id_sampah
        WHERE s.id_users = %s
        UNION ALL
        SELECT p.tanggal, 2, p.id_penarikan, NULL::varchar, NULL::float,
               -p.jumlah_penarikan
        FROM penarikan p
        WHERE p.id_users = %s
        ORDER BY tanggal, urutan, kode
    """, conn, params=(pengguna["id_users"], pengguna["id_users"]))

    halaman("RIWAYAT TRANSAKSI")
    if df.empty:
        print("Belum ada transaksi.")
        return
    print(f"{'Tanggal':<12}{'Keterangan':<32}{'Jumlah':>14}")
    print(GARIS)
    for r in df.itertuples():
        if pd.isna(r.berat):
            keterangan = "Tarik saldo"
        else:
            keterangan = f"Setor {r.jenis} {r.berat:g} kg"
        tanda = "+" if r.jumlah > 0 else "-"
        print(f"{str(r.tanggal):<12}{keterangan:<32}{tanda + rupiah(abs(r.jumlah)):>14}")


def tarik_saldo(conn, pengguna):
    cek_saldo(pengguna)
    if pengguna["saldo"] <= 0:
        print("Saldo kosong, belum ada yang dapat ditarik.")
        return
    jumlah = minta_angka("Jumlah penarikan (Rp) : ", int)
    if jumlah > pengguna["saldo"]:
        print("Penarikan ditolak: jumlah melebihi saldo.")
        return
    try:
        with conn.cursor() as cur:
            # syarat saldo >= jumlah dicek lagi di database agar saldo tidak pernah negatif
            cur.execute("UPDATE users SET saldo = saldo - %s "
                        "WHERE id_users = %s AND saldo >= %s",
                        (jumlah, pengguna["id_users"], jumlah))
            if cur.rowcount == 0:
                conn.rollback()
                print("Penarikan ditolak: saldo tidak mencukupi.")
                return
            cur.execute(
                "INSERT INTO penarikan (id_penarikan, tanggal, jumlah_penarikan, id_users) "
                "VALUES (%s, %s, %s, %s)",
                (buat_id(conn, "penarikan", "id_penarikan"),
                 date.today(), jumlah, pengguna["id_users"]))
        conn.commit()
    except Exception as e:
        conn.rollback()
        print("Penarikan gagal:", e)
        return
    sisa = ambil_satu(conn, "SELECT saldo FROM users WHERE id_users = %s",
                      (pengguna["id_users"],))["saldo"]
    print(f"Penarikan {rupiah(jumlah)} berhasil. Sisa saldo {rupiah(sisa)}.")


# ====================== 3.7 LAPORAN DAN PERINGKAT ==============================
def tentukan_periode():
    """Mengembalikan (tanggal_awal, tanggal_akhir) sebagai objek date."""
    bersihkan_layar()
    pilihan = tampil_menu("PILIH PERIODE LAPORAN", [
        ("1", "Harian"),
        ("2", "Mingguan (Senin - Minggu)"),
        ("3", "Bulanan"),
        ("4", "Tahunan"),
        ("5", "Semua waktu"),
    ])
    print()
    if pilihan == "1":
        awal = akhir = minta_tanggal("Tanggal (YYYY-MM-DD) : ")
    elif pilihan == "2":
        acuan = minta_tanggal("Tanggal acuan (YYYY-MM-DD) : ")
        awal = acuan - timedelta(days=acuan.weekday())      # hari Senin
        akhir = awal + timedelta(days=6)                    # hari Minggu
    elif pilihan == "3":
        awal = minta_tanggal("Bulan (YYYY-MM) : ", "%Y-%m")
        bulan_depan = date(awal.year + awal.month // 12, awal.month % 12 + 1, 1)
        akhir = bulan_depan - timedelta(days=1)
    elif pilihan == "4":
        awal = minta_tanggal("Tahun (YYYY) : ", "%Y")
        akhir = date(awal.year, 12, 31)
    else:
        awal, akhir = date.min, date.max
    return awal, akhir


def setoran_periode(conn, awal, akhir):
    """Mengambil setoran pada periode tertentu sebagai DataFrame pandas."""
    return pd.read_sql_query("""
        SELECT s.id_setoran, s.id_users, u.nama, s.id_sampah, sp.nama_sampah,
               s.berat_kg::float AS berat_kg, s.total_nilai
        FROM setoran s
        JOIN users u   ON u.id_users = s.id_users
        JOIN sampah sp ON sp.id_sampah = s.id_sampah
        WHERE s.tanggal BETWEEN %s AND %s
    """, conn, params=(awal, akhir))


def tampil_periode(awal, akhir):
    if awal == date.min:
        print("Periode : Semua waktu")
    else:
        print(f"Periode : {awal} s.d. {akhir}")


def laporan_rekap(df):
    rekap = (df.groupby(["id_sampah", "nama_sampah"], as_index=False)
               .agg(berat=("berat_kg", "sum"), nilai=("total_nilai", "sum"))
               .sort_values("id_sampah"))
    print(f"{'Jenis Sampah':<22}{'Berat (kg)':>12}{'Total Nilai':>16}")
    print(GARIS)
    for r in rekap.itertuples():
        print(f"{r.nama_sampah:<22}{r.berat:>12.2f}{rupiah(r.nilai):>16}")
    print(GARIS)
    print(f"{'TOTAL':<22}{rekap['berat'].sum():>12.2f}"
          f"{rupiah(rekap['nilai'].sum()):>16}")


def laporan_nasabah_rajin(df):
    rekap = (df.groupby(["id_users", "nama"], as_index=False)
               .agg(kali=("id_setoran", "count"),
                    berat=("berat_kg", "sum"),
                    nilai=("total_nilai", "sum")))
    # urut: setoran terbanyak, lalu berat terbesar, lalu nama
    rekap = rekap.sort_values(["kali", "berat", "nama"],
                              ascending=[False, False, True]).head(JUMLAH_PERINGKAT)
    print(f"{'No':<4}{'Nasabah':<22}{'Setor':>6}{'Berat (kg)':>12}{'Total Nilai':>16}")
    print(GARIS)
    for no, r in enumerate(rekap.itertuples(), start=1):
        print(f"{no:<4}{r.nama:<22}{r.kali:>6}{r.berat:>12.2f}"
              f"{rupiah(r.nilai):>16}")


def laporan_sampah_terlaris(df):
    rekap = (df.groupby(["id_sampah", "nama_sampah"], as_index=False)
               .agg(berat=("berat_kg", "sum"),
                    kali=("id_setoran", "count"),
                    nilai=("total_nilai", "sum")))
    # urut: berat terbesar, lalu setoran terbanyak, lalu nama
    rekap = rekap.sort_values(["berat", "kali", "nama_sampah"],
                              ascending=[False, False, True]).head(JUMLAH_PERINGKAT)
    print(f"{'No':<4}{'Jenis Sampah':<22}{'Berat (kg)':>12}{'Setor':>6}"
          f"{'Total Nilai':>16}")
    print(GARIS)
    for no, r in enumerate(rekap.itertuples(), start=1):
        print(f"{no:<4}{r.nama_sampah:<22}{r.berat:>12.2f}{r.kali:>6}"
              f"{rupiah(r.nilai):>16}")


def menu_laporan(conn):
    judul = {"1": "REKAP SETORAN PER JENIS SAMPAH",
             "2": "PERINGKAT NASABAH PALING RAJIN",
             "3": "PERINGKAT SAMPAH TERLARIS"}
    while True:
        bersihkan_layar()
        pilihan = tampil_menu("MENU LAPORAN", [
            ("1", "Rekap Setoran per Jenis Sampah"),
            ("2", "Peringkat Nasabah Paling Rajin"),
            ("3", "Peringkat Sampah Terlaris"),
            ("0", "Kembali"),
        ])
        if pilihan == "0":
            return
        awal, akhir = tentukan_periode()
        df = setoran_periode(conn, awal, akhir)
        halaman(judul[pilihan])
        tampil_periode(awal, akhir)
        if df.empty:
            print("Tidak ada data setoran pada periode ini.")
        elif pilihan == "1":
            laporan_rekap(df)
        elif pilihan == "2":
            laporan_nasabah_rajin(df)
        else:
            laporan_sampah_terlaris(df)
        jeda()


# ====================== 3.8 PROGRAM UTAMA DAN MENU =============================
def menu_admin(conn, pengguna):
    while True:
        bersihkan_layar()
        pilihan = tampil_menu("MENU ADMIN", [
            ("1", "Kelola Jenis & Harga Sampah"),
            ("2", "Setor Sampah"),
            ("3", "Laporan dan Peringkat"),
            ("0", "Logout"),
        ], f"Login sebagai: {pengguna['nama']}")
        if pilihan == "1":
            kelola_sampah(conn)
        elif pilihan == "2":
            setor_sampah(conn)
            jeda()
        elif pilihan == "3":
            menu_laporan(conn)
        else:
            return


def menu_nasabah(conn, pengguna):
    while True:
        # ambil ulang dari database supaya saldo selalu terbaru
        pengguna = ambil_satu(conn, "SELECT * FROM users WHERE id_users = %s",
                              (pengguna["id_users"],))
        bersihkan_layar()
        pilihan = tampil_menu("MENU NASABAH", [
            ("1", "Cek Saldo"),
            ("2", "Riwayat Transaksi"),
            ("3", "Tarik Saldo"),
            ("0", "Logout"),
        ], f"{pengguna['nama']} | Saldo {rupiah(pengguna['saldo'])}")
        if pilihan == "1":
            halaman("CEK SALDO")
            cek_saldo(pengguna)
        elif pilihan == "2":
            riwayat_transaksi(conn, pengguna)
        elif pilihan == "3":
            halaman("TARIK SALDO")
            tarik_saldo(conn, pengguna)
        else:
            return
        jeda()


def main():
    conn = connectDB()
    if conn is None:
        return
    try:
        while True:
            bersihkan_layar()
            pilihan = tampil_menu("ECOCASH", [
                ("1", "Login"),
                ("2", "Registrasi Nasabah"),
                ("0", "Keluar"),
            ], "Tukar Sampahmu Menjadi Uang")
            if pilihan == "0":
                print("Terima kasih telah menggunakan EcoCash.")
                return
            if pilihan == "2":
                registrasi(conn)
                jeda()
                continue
            pengguna = login(conn)
            if pengguna is None:
                jeda()
                continue
            if pengguna["id_role"] == ROLE_ADMIN:
                menu_admin(conn, pengguna)
            else:
                menu_nasabah(conn, pengguna)
    except (EOFError, KeyboardInterrupt):
        print("\nProgram dihentikan.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
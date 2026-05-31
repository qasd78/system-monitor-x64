import os
import winreg
import tkinter as tk
from tkinter import ttk, messagebox
import psutil

# Пробуем импортировать библиотеку для NVML (NVIDIA GPU)
try:
    import pynvml
    pynvml.nvmlInit()
    NVML_AVAILABLE = True
except Exception:
    NVML_AVAILABLE = False


class AdvancedSystemManager:

    def __init__(self, root):
        self.root = root
        self.root.title("Расширенный Системный Менеджер + Winlogon Редактор")
        self.root.geometry("980x730")

        self.sort_reverse = False

        # Главный контейнер с отступами
        main_frame = ttk.Frame(root, padding=10)
        main_frame.pack(fill="both", expand=True)

        # Панель вкладок
        self.notebook = ttk.Notebook(main_frame)
        self.notebook.pack(fill="both", expand=True)

        self.tab_tasks = ttk.Frame(self.notebook)
        self.tab_startup = ttk.Frame(self.notebook)
        self.tab_winlogon = ttk.Frame(self.notebook) # <-- НОВАЯ ВКЛАДКА

        self.notebook.add(self.tab_tasks, text="Диспетчер задач")
        self.notebook.add(self.tab_startup, text="Менеджер автозагрузки")
        self.notebook.add(self.tab_winlogon, text="Редактор Winlogon")

        # Инициализация вкладок
        self.setup_tasks_tab()
        self.setup_startup_tab()
        self.setup_winlogon_tab()

        # Панель мониторинга ресурсов внизу
        self.setup_hardware_monitor(main_frame)

    # ==========================================
    # ВКЛАДКА: ДИСПЕТЧЕР ЗАДАЧ
    # ==========================================
    def setup_tasks_tab(self):
        filter_frame = ttk.Frame(self.tab_tasks)
        filter_frame.pack(fill="x", padx=5, pady=5)

        ttk.Label(filter_frame, text="Поиск процесса:").pack(side="left", padx=5)
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *args: self.filter_processes())
        self.search_entry = ttk.Entry(filter_frame, textvariable=self.search_var)
        self.search_entry.pack(side="left", fill="x", expand=True, padx=5)

        table_frame = ttk.Frame(self.tab_tasks)
        table_frame.pack(fill="both", expand=True, padx=5, pady=5)

        scrollbar = ttk.Scrollbar(table_frame)
        scrollbar.pack(side="right", fill="y")

        self.process_tree = ttk.Treeview(
            table_frame,
            columns=("PID", "Name", "Type"),
            show="headings",
            yscrollcommand=scrollbar.set,
        )
        self.process_tree.pack(fill="both", expand=True)
        scrollbar.config(command=self.process_tree.yview)

        self.process_tree.heading("PID", text="PID ↕", command=lambda: self.sort_column("PID", False))
        self.process_tree.heading("Name", text="Имя процесса ↕", command=lambda: self.sort_column("Name", False))
        self.process_tree.heading("Type", text="Тип процесса ↕", command=lambda: self.sort_column("Type", False))

        self.process_tree.column("PID", width=100, anchor="center")
        self.process_tree.column("Name", width=500, anchor="w")
        self.process_tree.column("Type", width=200, anchor="center")

        # Подсветка системных процессов красным
        self.process_tree.tag_configure("system", background="#f8d7da", foreground="#721c24")
        self.process_tree.tag_configure("user", background="#ffffff", foreground="#000000")

        self.process_tree.bind("<<TreeviewSelect>>", self.show_process_details)

        self.details_frame = ttk.LabelFrame(self.tab_tasks, text=" Детали выбранного процесса ")
        self.details_frame.pack(fill="x", padx=5, pady=5)

        self.details_label = ttk.Label(
            self.details_frame, text="Выберите процесс из списка для просмотра деталей...", padding=5
        )
        self.details_label.pack(side="left")

        btn_frame = ttk.Frame(self.tab_tasks)
        btn_frame.pack(fill="x", padx=5, pady=5)

        ttk.Button(btn_frame, text="Обновить список", command=self.refresh_processes).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Завершить процесс", command=self.kill_process).pack(side="right", padx=5)

        self.refresh_processes()

    def is_system_process(self, proc):
        try:
            exe_path = proc.exe().lower()
            if "system32" in exe_path or "syswow64" in exe_path:
                return True
        except (psutil.AccessDenied, psutil.NoSuchProcess):
            return True
        return False

    def refresh_processes(self):
        self.all_processes = []
        for proc in psutil.process_iter(["pid", "name"]):
            try:
                pid = proc.info["pid"]
                name = proc.info["name"]
                is_sys = self.is_system_process(proc)
                proc_type = "Системный (Защищен)" if is_sys else "Сторонний"
                tag = "system" if is_sys else "user"
                self.all_processes.append((pid, name, proc_type, tag))
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        self.filter_processes()

    def filter_processes(self):
        query = self.search_var.get().lower()
        for item in self.process_tree.get_children():
            self.process_tree.delete(item)
        for pid, name, proc_type, tag in self.all_processes:
            if query in name.lower() or query in str(pid):
                self.process_tree.insert("", "end", values=(pid, name, proc_type), tags=(tag,))

    def sort_column(self, col, reverse):
        l = [(self.process_tree.set(k, col), k) for k in self.process_tree.get_children("")]
        if col == "PID":
            l.sort(key=lambda t: int(t[0]), reverse=reverse)
        else:
            l.sort(reverse=reverse)
        for index, (val, k) in enumerate(l):
            self.process_tree.move(k, "", index)
        self.process_tree.heading(col, command=lambda: self.sort_column(col, not reverse))

    def show_process_details(self, event):
        selected = self.process_tree.selection()
        if not selected:
            return
        pid = int(self.process_tree.item(selected[0])["values"][0])
        try:
            proc = psutil.Process(pid)
            username = proc.username()
            memory_info = proc.memory_info().rss / (1024 * 1024)
            info_text = f"PID: {pid} | Пользователь: {username} | Память: {memory_info:.2f} МБ"
            self.details_label.config(text=info_text)
        except Exception:
            self.details_label.config(text="Системный процесс Windows (Доступ к метаданным ограничен).")

    def kill_process(self):
        selected_item = self.process_tree.selection()
        if not selected_item:
            messagebox.showwarning("Ошибка", "Пожалуйста, выберите процесс из списка!")
            return
            
        process_data = self.process_tree.item(selected_item)["values"]
        pid = int(process_data[0])
        name = process_data[1]
        proc_type = process_data[2]

        if "Системный" in proc_type:
            messagebox.showerror(
                "Действие заблокировано", 
                f"Критическая ошибка: Процесс '{name}' (PID: {pid}) является системным!\n"
                "Его завершение заблокировано для предотвращения сбоя Windows."
            )
            return

        if messagebox.askyesno("Подтверждение", f"Вы уверены, что хотите завершить процесс {name} (PID: {pid})?"):
            try:
                psutil.Process(pid).terminate()
                messagebox.showinfo("Успех", f"Процесс {name} успешно завершен.")
                self.refresh_processes()
            except Exception as e:
                messagebox.showerror("Ошибка", f"Не удалось завершить: {e}")

    # ==========================================
    # ВКЛАДКА: МЕНЕДЖЕР АВТОЗАГРУЗКИ (Run / RunOnce)
    # ==========================================
    def setup_startup_tab(self):
        frame = ttk.Frame(self.tab_startup)
        frame.pack(fill="both", expand=True, padx=5, pady=5)

        scrollbar = ttk.Scrollbar(frame)
        scrollbar.pack(side="right", fill="y")

        self.startup_tree = ttk.Treeview(
            frame, columns=("Location", "Name", "Path"), show="headings", yscrollcommand=scrollbar.set
        )
        self.startup_tree.pack(fill="both", expand=True)
        scrollbar.config(command=self.startup_tree.yview)

        self.startup_tree.heading("Location", text="Ключ реестра")
        self.startup_tree.heading("Name", text="Имя параметра")
        self.startup_tree.heading("Path", text="Путь к файлу")

        self.startup_tree.column("Location", width=150, anchor="w")
        self.startup_tree.column("Name", width=200, anchor="w")
        self.startup_tree.column("Path", width=500, anchor="w")

        btn_frame = ttk.Frame(self.tab_startup)
        btn_frame.pack(fill="x", padx=5, pady=5)

        ttk.Button(btn_frame, text="Обновить список", command=self.load_startup).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Удалить из автозагрузки", command=self.delete_startup_entry).pack(side="right", padx=5)

        self.load_startup()

    def get_registry_keys(self, root_key, sub_key, location_name):
        items = []
        try:
            key = winreg.OpenKey(root_key, sub_key, 0, winreg.KEY_READ)
            index = 0
            while True:
                try:
                    name, value, _ = winreg.EnumValue(key, index)
                    items.append((location_name, name, value, root_key, sub_key))
                    index += 1
                except OSError:
                    break
            winreg.CloseKey(key)
        except WindowsError:
            pass
        return items

    def load_startup(self):
        for item in self.startup_tree.get_children():
            self.startup_tree.delete(item)

        self.startup_entries = []
        self.startup_entries.extend(self.get_registry_keys(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", "HKCU: Run"))
        self.startup_entries.extend(self.get_registry_keys(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\RunOnce", "HKCU: RunOnce"))
        self.startup_entries.extend(self.get_registry_keys(winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Run", "HKLM: Run"))
        self.startup_entries.extend(self.get_registry_keys(winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\RunOnce", "HKLM: RunOnce"))

        for index, entry in enumerate(self.startup_entries):
            self.startup_tree.insert("", "end", iid=str(index), values=(entry[0], entry[1], entry[2]))

    def delete_startup_entry(self):
        selected_item = self.startup_tree.selection()
        if not selected_item:
            messagebox.showwarning("Ошибка", "Выберите запись для удаления!")
            return

        entry_idx = int(selected_item[0])
        location_name, param_name, _, root_key, sub_key = self.startup_entries[entry_idx]

        if messagebox.askyesno("Подтверждение", f"Удалить '{param_name}' из автозагрузки?"):
            try:
                key = winreg.OpenKey(root_key, sub_key, 0, winreg.KEY_SET_VALUE)
                winreg.DeleteValue(key, param_name)
                winreg.CloseKey(key)
                messagebox.showinfo("Успех", f"Запись '{param_name}' удалена.")
                self.load_startup()
            except WindowsError:
                messagebox.showerror("Ошибка", "Не удалось удалить запись. Запустите от Администратора.")

    # ==========================================
    # НОВАЯ ВКЛАДКА: ПРОСМОТР ВЕТКИ WINLOGON
    # ==========================================
    def setup_winlogon_tab(self):
        """Создает элементы для полного сканирования параметров ветки Winlogon"""
        frame = ttk.Frame(self.tab_winlogon)
        frame.pack(fill="both", expand=True, padx=5, pady=5)

        scrollbar = ttk.Scrollbar(frame)
        scrollbar.pack(side="right", fill="y")

        self.winlogon_tree = ttk.Treeview(
            frame, columns=("Param", "Type", "Value"), show="headings", yscrollcommand=scrollbar.set
        )
        self.winlogon_tree.pack(fill="both", expand=True)
        scrollbar.config(command=self.winlogon_tree.yview)

        self.winlogon_tree.heading("Param", text="Имя параметра Winlogon")
        self.winlogon_tree.heading("Type", text="Тип данных")
        self.winlogon_tree.heading("Value", text="Текущее значение (Запускаемый файл)")

        self.winlogon_tree.column("Param", width=200, anchor="w")
        self.winlogon_tree.column("Type", width=120, anchor="center")
        self.winlogon_tree.column("Value", width=600, anchor="w")

        # Кнопка для ручного обновления ветки
        btn_frame = ttk.Frame(self.tab_winlogon)
        btn_frame.pack(fill="x", padx=5, pady=5)

        ttk.Button(btn_frame, text="Обновить параметры Winlogon", command=self.load_winlogon_data).pack(side="left", padx=5)
        
        # Информационная плашка для пользователя
        ttk.Label(btn_frame, text="* Внимание: Shell должен быть равен 'explorer.exe'. Любые другие значения могут быть вирусами.", 
                  foreground="gray").pack(side="right", padx=10)

        self.load_winlogon_data()

    def load_winlogon_data(self):
        """Считывает абсолютно все параметры из ветки реестра Winlogon"""
        for item in self.winlogon_tree.get_children():
            self.winlogon_tree.delete(item)

        path_winlogon = r"Software\Microsoft\Windows NT\CurrentVersion\Winlogon"
        types_map = {1: "REG_SZ", 2: "REG_EXPAND_SZ", 3: "REG_BINARY", 4: "REG_DWORD"}

        try:
            # Открываем ветку Winlogon в HKLM (Локальный компьютер)
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path_winlogon, 0, winreg.KEY_READ)
            index = 0
            while True:
                try:
                    name, value, val_type = winreg.EnumValue(key, index)
                    type_str = types_map.get(val_type, f"Тип {val_type}")
                    
                    # Закидываем в таблицу
                    self.winlogon_tree.insert("", "end", values=(name, type_str, str(value)))
                    index += 1
                except OSError:
                    break # Параметры закончились
            winreg.CloseKey(key)
        except WindowsError as e:
            self.winlogon_tree.insert("", "end", values=("Ошибка доступа", "-", f"Не удалось прочитать реестр: {e}"))

    # ==========================================
    # ИНИЦИАЛИЗАЦИЯ И ОБНОВЛЕНИЕ МОНИТОРА ЖЕЛЕЗА
    # ==========================================
    def setup_hardware_monitor(self, parent):
        monitor_frame = ttk.LabelFrame(parent, text=" Мониторинг ресурсов системы в реальном времени ")
        monitor_frame.pack(fill="x", padx=5, pady=10)

        cpu_frame = ttk.Frame(monitor_frame)
        cpu_frame.pack(fill="x", padx=10, pady=5)
        self.cpu_label = ttk.Label(cpu_frame, text="Загрузка ЦП (CPU): 0%", width=25)
        self.cpu_label.pack(side="left")
        self.cpu_progress = ttk.Progressbar(cpu_frame, orient="horizontal", length=400, mode="determinate")
        self.cpu_progress.pack(side="left", fill="x", expand=True, padx=10)

        gpu_frame = ttk.Frame(monitor_frame)
        gpu_frame.pack(fill="x", padx=10, pady=5)
        self.gpu_label = ttk.Label(gpu_frame, text="Загрузка ГПУ (GPU): 0%", width=25)
        self.gpu_label.pack(side="left")
        self.gpu_progress = ttk.Progressbar(gpu_frame, orient="horizontal", length=400, mode="determinate")
        self.gpu_progress.pack(side="left", fill="x", expand=True, padx=10)

        self.update_hardware_stats()

    def update_hardware_stats(self):
        cpu_usage = psutil.cpu_percent()
        self.cpu_label.config(text=f"Загрузка ЦП (CPU): {cpu_usage}%")
        self.cpu_progress["value"] = cpu_usage

        gpu_usage = 0
        if NVML_AVAILABLE:
            try:
                handle = pynvml.nvmlDeviceGetHandleByIndex(0)
                utilization = pynvml.nvmlDeviceGetUtilizationRates(handle)
                gpu_usage = utilization.gpu
                self.gpu_label.config(text=f"Загрузка ГПУ (GPU): {gpu_usage}%")
            except Exception:
                self.gpu_label.config(text="Загрузка ГПУ (GPU): Ошибка чтения")
        else:
            self.gpu_label.config(text="Загрузка ГПУ (GPU): Н/Д (Нужен NVML/NVIDIA)")

        self.gpu_progress["value"] = gpu_usage
        self.root.after(1500, self.update_hardware_stats)


if __name__ == "__main__":
    root = tk.Tk()
    app = AdvancedSystemManager(root)
    root.mainloop()
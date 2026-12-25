"""Local playback and offline captions for explicitly selected room sources."""

import json

from pathlib import Path

import queue
import random

import sys

import threading

import time

import tkinter as tk
from tkinter import font, ttk

import numpy as np
from PIL import Image, ImageOps, ImageTk



from .audio import AudioOutput

from .matrix_theme import BG, PANEL, TEXT, GREEN





class RoomTools:

    def __init__(self, app):

        self.app = app

        self.listening = {}

        self.captions = {}

        self.window = None

        self.audio = queue.Queue(maxsize=600)

        self.results = queue.Queue()

        self.decoder = None
        self.caption_error = ''
        self.last_caption_audio = 0.0

        self.caption_colors = {}
        self.palette = ['#75e4ad','#9bc4ff','#ffc48b','#eab1ff','#ff9db5','#e8df87']
        random.shuffle(self.palette)
        self.last_section = None
        self.partial_start = None

        self.host_media = None

        self.neon_target = None
        self.neon_canvases = {}
        self.neon_clip = None
        self.neon_job = None
        self.neon_frame = 0

    def subscribe(self):

        selection = tuple(self.listening), tuple(self.captions)

        self.app.worker.media_selection = selection

        hub = self.app.host.hub

        media = getattr(getattr(hub, 'mixer', None), 'media', None)

        if self.host_media is not None and self.host_media is not media:

            self.host_media.remove('desktop')

        self.host_media = media

        if media is not None:

            if any(selection):

                media.subscribe('desktop', *selection)

            else:

                media.remove('desktop')



    def menu(self, event, index):

        if index >= len(self.app.card_devices):

            return

        device = self.app.card_devices[index]

        key, name = device['id'], device['name']

        if getattr(self, 'context_menu', None):

            self.context_menu.destroy()

        menu = self.context_menu = tk.Menu(self.app.root, tearoff=False, bg=PANEL, fg=TEXT,

                       activebackground='#254a32', activeforeground=GREEN)

        menu.add_command(label='Stop listening' if key in self.listening else 'Listen to device',

                         command=lambda: self.toggle_listen(key))

        menu.add_command(label=('Disable' if key in self.captions else 'Enable') + ' speech to text',

                         command=lambda: self.toggle_caption(key, name))

        hub = self.app.host.hub
        if self.app.role.get() == 'Host' and hub is not None:
            enabled = hub.mixer.local_noise_filter(key)
            if enabled is not None:
                action = 'Disable' if enabled else 'Enable'
                menu.add_separator()
                menu.add_command(label=f'{action} noise filter (this computer only)',
                                 command=lambda: hub.mixer.toggle_local_noise_filter(key))

        menu.tk_popup(event.x_root, event.y_root)



    def toggle_listen(self, key):

        if key in self.listening:

            self.listening.pop(key).stop()

        else:

            import sounddevice as sd

            try:

                device = sd.query_devices(kind='output')

                if any(word in device['name'].lower() for word in ('cable', 'veyra', 'sound mapper', 'primary sound driver')):

                    raise ValueError('Set your Windows default playback device to headphones, then try again.')

                output = AudioOutput()

                output.start(device['index'])

                self.listening[key] = output

            except Exception as error:

                self.app.messages.showerror('Listen to device', str(error))

        self.subscribe()



    def toggle_caption(self, key, name):

        if key in self.captions:

            del self.captions[key]

            self.subscribe()

            return

        if self.decoder is None or not self.decoder.is_alive():

            base = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent.parent))

            model = base / 'speech-model'

            if not model.is_dir() and not getattr(sys, 'frozen', False):
                model = base / 'work' / 'caption-model' / 'vosk-model-en-us-0.22-lgraph'
            if not model.is_dir():

                self.app.messages.showinfo('Speech to text', 'Use the Veyra build with the offline speech model included.')

                return

            self.caption_error = ''
            self.decoder = threading.Thread(target=self.decode, args=(model,), daemon=True)

            self.decoder.start()

        self.captions[key] = name

        self.open_transcript()

        self.subscribe()



    def open_transcript(self):

        if self.window and self.window.winfo_exists():

            self.window.deiconify()

            self.window.lift()

            return

        self.window = tk.Toplevel(self.app.root)

        self.window.title('Veyra | Speech to text')

        self.window.configure(bg=BG)

        self.window.geometry('660x420')

        # Keep this top-level window unowned so it minimizes independently.

        toolbar = tk.Frame(self.window, bg=PANEL)
        toolbar.pack(fill='x', padx=12, pady=(12,0))
        self.app.button(toolbar, '⚙', self.caption_settings).pack(side='right')
        self.caption_font = font.Font(root=self.window, family='Segoe UI', size=13)
        self.name_font = font.Font(root=self.window, family='Segoe UI', size=13, weight='bold')
        self.transcript = tk.Text(self.window, bg=BG, fg='#ffffff', font=self.caption_font,
                                  wrap='word', padx=18, pady=16, state='disabled')
        self.transcript.pack(fill='both', expand=True, padx=12, pady=12)
        self.live_text = tk.StringVar(value='Waiting for speech routed to the call…')
        tk.Label(self.window, textvariable=self.live_text, wraplength=600, bg=PANEL, fg=GREEN).pack(fill='x', padx=12, pady=(0,12))
        self.last_section = self.partial_start = None
        self.window.protocol('WM_DELETE_WINDOW', self.window.withdraw)

    def caption_settings(self):
        if getattr(self, 'font_controls', None) and self.font_controls.winfo_exists():
            self.font_controls.destroy()
            return
        controls = self.font_controls = tk.Frame(self.window, bg=PANEL, padx=12, pady=8)
        controls.pack(fill='x', padx=12, before=self.transcript)
        family = tk.StringVar(value=self.caption_font.cget('family'))
        size = tk.StringVar(value=str(self.caption_font.cget('size')))
        ttk.Label(controls,text='Font').pack(side='left',padx=5)
        families = sorted({f for f in font.families(self.window) if not f.startswith('@')},key=str.casefold)
        selector = ttk.Combobox(controls, textvariable=family, values=families, state='readonly', width=24)
        selector.pack(side='left',padx=5)
        ttk.Label(controls,text='Size').pack(side='left',padx=5)
        scale = ttk.Combobox(controls, textvariable=size, values=list(range(9,33)), state='readonly', width=4)
        scale.pack(side='left',padx=5)
        def apply(event):
            for face in (self.caption_font,self.name_font):
                face.configure(family=family.get(),size=int(size.get()))
        selector.bind('<<ComboboxSelected>>',apply)
        scale.bind('<<ComboboxSelected>>',apply)

    def show_caption(self, kind, key, words, first, last):
        if self.partial_start is not None:
            self.transcript.delete(self.partial_start, 'end-1c')
            self.partial_start = None
        if not words:
            return
        previous = self.last_section
        new_section = previous is None or previous[0] != key or first-previous[1] >= 2
        if kind == 'live':
            self.partial_start = self.transcript.index('end-1c')
        if new_section:
            if previous:
                self.transcript.insert('end','\n\n')
            if key not in self.caption_colors:
                index = len(self.caption_colors)
                self.caption_colors[key] = self.palette[index % len(self.palette)]
            self.transcript.tag_configure(key,foreground=self.caption_colors[key],font=self.name_font)
            self.transcript.insert('end',self.captions[key]+': ',key)
        else:
            self.transcript.insert('end',' ')
        self.transcript.insert('end',words)
        if kind == 'final':
            self.last_section = (key,last)
        self.transcript.see('end')
    def packet(self, packet):

        key = packet[1:9].hex()

        if packet[:1] == b'L' and key in self.listening:

            self.listening[key].feed(np.frombuffer(packet, dtype='<i2', offset=9).astype(np.float32)/32768)

        elif packet[:1] == b'T' and key in self.captions:

            try:

                self.last_caption_audio = time.monotonic()
                self.audio.put_nowait((key, packet[9:], self.last_caption_audio))

            except queue.Full:

                pass



    def decode(self, path):

        try:

            from vosk import Model, KaldiRecognizer, SetLogLevel

            SetLogLevel(-1)

            model = Model(str(path))

        except Exception as error:

            self.results.put(('error', '', str(error)))

            return

        active = None

        def finish():
            if active is None:
                return
            key, recognizer, first, last, partial = active
            words = json.loads(recognizer.FinalResult()).get('text', '')
            self.results.put(('final', key, words or partial, first, last))

        try:
            while True:
                try:
                    key, pcm, stamp = self.audio.get(timeout=.1)
                except queue.Empty:
                    if active and time.monotonic()-active[3] >= 2:
                        finish()
                        active = None
                    continue
                if key not in self.captions:
                    continue
                pcm_samples = np.frombuffer(pcm,dtype='<i2').astype(np.float32)
                audible = bool(np.mean(pcm_samples*pcm_samples) >= 25)
                if active and (key != active[0] or stamp-active[3] >= 2):
                    finish()
                    active = None
                if active is None and not audible:
                    continue
                if active is None:
                    active = (key, KaldiRecognizer(model, 48000), stamp, stamp, '')
                _, recognizer, first, last, previous = active
                if audible:last=stamp
                if recognizer.AcceptWaveform(pcm):
                    words = json.loads(recognizer.Result()).get('text', '')
                    self.results.put(('final', key, words or previous, first, last))
                    active = None
                else:
                    partial = json.loads(recognizer.PartialResult()).get('partial', '')
                    if partial and partial != previous:
                        self.results.put(('live', key, partial, first, stamp))
                    active = (key, recognizer, first, last, partial or previous)
        except Exception as error:
            self.results.put(('error', '', str(error)))
    def update(self, devices, animated):

        if self.host_media:

            for packet in self.host_media.drain('desktop'):

                self.packet(packet)

        while True:

            try:

                kind,key,text,*timing = self.results.get_nowait()
            except queue.Empty:
                break
            if self.window and self.window.winfo_exists():
                if kind == 'error':
                    self.caption_error = 'Speech recognition failed. ' + text
                elif key in self.captions:
                    self.transcript.configure(state='normal')
                    self.show_caption(kind,key,text,*timing)
                    self.transcript.configure(state='disabled')

        now = time.monotonic()

        if self.window and self.window.winfo_exists():
            selected = [d for d in devices if d['id'] in self.captions]
            if self.caption_error:
                status = self.caption_error
            elif not selected:
                status = 'Right-click a connected microphone to enable speech to text.'
            elif all(d['muted'] for d in selected):
                status = 'Selected microphones are muted.'
            elif now - self.last_caption_audio > 1:
                status = 'Waiting for call output from ' + ', '.join(d['name'] for d in selected)
            else:
                status = 'Listening for speech in the call output...'
            if self.live_text.get() != status:
                self.live_text.set(status)

        target = next((i for i, device in enumerate(devices)
                       if device['active'] and not device['muted']), None)
        self.set_neon_cards(len(devices) if animated else 0, target)

    def set_neon_cards(self, count, target):
        self.neon_target = target
        for index in tuple(self.neon_canvases):
            if index >= count:
                self.neon_canvases.pop(index).destroy()
        if not count:
            if self.neon_job is not None:
                self.app.root.after_cancel(self.neon_job)
                self.neon_job = None
            return
        if self.neon_clip is None:
            base = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent.parent))
            try:
                self.neon_clip = Image.open(base / 'assets' / 'speaker-neon.webp')
            except OSError:
                return
        for index in range(count):
            if index not in self.neon_canvases:
                self.neon_canvases[index] = self.create_neon_canvas(index)
            canvas = self.neon_canvases[index]
            canvas.tk.call('raise', canvas._w)
        if self.neon_job is None:
            self.neon_job = self.app.root.after_idle(self.draw_neon_frame)

    def create_neon_canvas(self, index):
        card = self.app.card_widgets[index][0].master
        canvas = tk.Canvas(card, bd=0, highlightthickness=0)
        inset = card.winfo_pixels(card.cget('highlightthickness'))
        canvas.place(x=inset, y=inset, relwidth=1, relheight=1,
                     width=-2*inset, height=-2*inset, bordermode='outside')
        canvas.bind('<Button-3>', lambda event: self.menu(event, index))
        canvas.bind('<Button-1>', lambda event: self.click_neon_control(event, index))
        canvas.background_image = canvas.create_image(0, 0, anchor='nw')
        return canvas

    def draw_neon_frame(self):
        clip = self.neon_clip
        clip.seek(self.neon_frame)
        rgb = clip.convert('RGB')
        black = Image.new('RGB', rgb.size)
        frames = {True: Image.blend(rgb, black, .30), False: Image.blend(rgb, black, .70)}
        for index, canvas in self.neon_canvases.items():
            size = (canvas.winfo_width(), canvas.winfo_height())
            frame = ImageOps.fit(frames[index == self.neon_target], size, Image.Resampling.BILINEAR)
            canvas.neon_photo = ImageTk.PhotoImage(frame, master=canvas)
            canvas.itemconfigure(canvas.background_image, image=canvas.neon_photo)
            self.draw_neon_controls(canvas, index)
        self.neon_frame = (self.neon_frame + 1) % clip.n_frames
        self.neon_job = self.app.root.after(50, self.draw_neon_frame)

    def neon_bounds(self, canvas, widget):
        x = widget.winfo_x() - canvas.winfo_x()
        y = widget.winfo_y() - canvas.winfo_y()
        return x, y, x + widget.winfo_width(), y + widget.winfo_height()

    def outlined_neon_text(self, canvas, widget, centered=False):
        x, y, right, bottom = self.neon_bounds(canvas, widget)
        x = (x + right) // 2 if centered else x + 2
        y = (y + bottom) // 2
        options = dict(text=widget.cget('text'), font=widget.cget('font'),
                       anchor='center' if centered else 'w', tags='overlay')
        for dx, dy in ((-1, -1), (-1, 1), (1, -1), (1, 1), (-1, 0),
                       (1, 0), (0, -1), (0, 1)):
            canvas.create_text(x + dx, y + dy, fill='#030806', **options)
        canvas.create_text(x, y, fill=widget.cget('fg'), **options)

    def draw_neon_controls(self, canvas, index):
        label, bar, host = self.app.card_widgets[index]
        canvas.delete('overlay')
        self.outlined_neon_text(canvas, label)
        x, y, right, bottom = self.neon_bounds(canvas, bar)
        canvas.create_rectangle(x, y, right, bottom, fill=bar.cget('bg'),
                                width=0, tags='overlay')
        _, _, level, _ = bar.coords(bar.fill)
        canvas.create_rectangle(x, y, x + level, bottom, fill=bar.itemcget(bar.fill, 'fill'),
                                width=0, tags='overlay')
        for control, caption in ((host, host.host_caption), (host.personal, host.personal_caption)):
            if not control.place_info():
                continue
            x, y, right, bottom = self.neon_bounds(canvas, control)
            color = '#ff798c' if str(control.cget('image')) == str(self.app.mic_images[1]) else '#8affad'
            canvas.create_rectangle(x, y, right, bottom, outline='#030806', width=3, tags='overlay')
            canvas.create_rectangle(x, y, right, bottom, outline=color, tags='overlay')
            canvas.create_image((x+right)//2, (y+bottom)//2, image=control.cget('image'), tags='overlay')
            self.outlined_neon_text(canvas, caption, centered=True)

    def click_neon_control(self, event, index):
        canvas = event.widget
        host = self.app.card_widgets[index][2]
        for control in (host, host.personal):
            if control.place_info() and control.cget('state') == 'normal':
                x, y, right, bottom = self.neon_bounds(canvas, control)
                if x <= event.x <= right and y <= event.y <= bottom:
                    control.invoke()
                    return

    def reset(self):
        self.set_neon_cards(0, None)

        for output in self.listening.values():

            output.stop()

        self.listening.clear()

        self.captions.clear()

        self.caption_colors.clear()
        self.last_section = self.partial_start = None

        self.subscribe()

        if self.window and self.window.winfo_exists():

            self.window.destroy()

"""Standalone Tk geometry rehearsal. No Veyra application or audio imports."""
import ast
import json
from pathlib import Path
from types import SimpleNamespace
import tkinter as tk
from tkinter import ttk

from PIL import ImageTk
from michub.branding import icon_image, mic_icon, copy_icon, exit_icon, plus_icon, refresh_icon, eye_icon
from michub.dialogs import Dialog, Messages
from michub.mic_visuals import microphone_colors
from michub.matrix_theme import BG, PANEL, TEXT, MUTED, GREEN, ScrollPage, wrap_to_width

SOURCE = Path(__file__).with_name("desktop_app.py")
module = ast.parse(SOURCE.read_text(encoding="utf-8"))
app = next(node for node in module.body if isinstance(node, ast.ClassDef) and node.name == "App")
methods = {node.name: node for node in app.body if isinstance(node, ast.FunctionDef)}
initializer = methods["__init__"]
source_text = SOURCE.read_text(encoding="utf-8")
statements = [ast.get_source_segment(source_text, node) for node in initializer.body]
start = next(i for i, text in enumerate(statements) if text.startswith("self.style=ttk.Style()"))
end = next(i for i, text in enumerate(statements) if text.startswith("self.room_tools=RoomTools"))
layout = initializer.body[start:end]
# Only the static layout segment is evaluated. All external actions are stubs.
allowed = ("label", "button", "build_settings", "advanced_toggle",
           "change_role", "confirm_microphone", "slot_action", "update_placeholder",
           "update_connect_availability", "welcome_room", "toggle_mute", "render_cards",
           "refresh_certificate", "current_certificate", "layout_certificate_buttons")
cls = ast.parse("class Mockup: pass").body[0]
cls.body = [methods[name] for name in allowed]
exec(compile(ast.fix_missing_locations(ast.Module(body=[cls],type_ignores=[])),str(SOURCE),"exec"))
fn = ast.parse("def build_ui(self): pass").body[0]
fn.body = layout
exec(compile(ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[])),str(SOURCE),"exec"))
theme_path = SOURCE.parent / "michub" / "matrix_theme.py"
theme_text = theme_path.read_text(encoding="utf-8")
theme_part = theme_text[:theme_text.index(" # Native dark caption")]
theme_env={}
exec(compile(theme_part,str(theme_path),"exec"),theme_env)


def settle(root):
    for _ in range(3):
        root.update_idletasks()
        root.update()
    assert not root.fixture_callback_errors, root.fixture_callback_errors


def choices(parent):
    for child in parent.winfo_children():
        yield child
        yield from choices(child)


def by_text(parent, text):
    for widget in choices(parent):
        if "text" in widget.keys() and text in str(widget.cget("text")):
            return widget
    raise AssertionError(f"Missing text: {text}")


def rect(widget):
    return [widget.winfo_rootx(), widget.winfo_rooty(), widget.winfo_width(), widget.winfo_height()]


def visible(widget, viewport):
    a,b,w,h=rect(widget)
    x,y,vw,vh=rect(viewport)
    return bool(widget.winfo_ismapped() and w>1 and h>1 and
                x-1<=a and y-1<=b and a+w<=x+vw+1 and b+h<=y+vh+1)


def geometry(widget, viewport):
    return {"widget": rect(widget), "viewport": rect(viewport), "visible": visible(widget,viewport),
            "requested": [widget.winfo_reqwidth(),widget.winfo_reqheight()]}


def wrapped(widget, viewport, *, fits=True):
    evidence=geometry(widget,viewport)
    wrap = int(widget.cget("wraplength"))
    evidence["wrap_px"]=wrap
    evidence["text"]=widget.cget("text")
    assert wrap==widget.winfo_width()-4, evidence
    assert widget.winfo_height()>=widget.winfo_reqheight(), evidence
    assert widget.winfo_reqwidth()<=widget.winfo_width()+2, evidence
    if fits:assert evidence["visible"], evidence
    return evidence


def press_space(root, button):
    button.event_generate("<KeyPress-space>")
    button.event_generate("<KeyRelease-space>")
    done=tk.BooleanVar(root)
    root.after(170,lambda:done.set(True))
    root.wait_variable(done)
    settle(root)


def keyboard_to(root, first, target):
    first.focus_force()
    settle(root)
    steps=0
    while root.focus_get()!=target and steps<60:
        active=root.focus_get()
        assert active is not None
        active.event_generate("<KeyPress-Tab>")
        active.event_generate("<KeyRelease-Tab>")
        settle(root)
        steps+=1
    assert root.focus_get()==target, (first,target,root.focus_get())
    return steps


def scroll(page, root, mode, fraction=1.0):
    if mode=="wheel":
        page.body.event_generate("<MouseWheel>",delta=-1200)
    else:
        # Tcl dispatches the actual scrollbar's command callback.
        bar = next(child for child in page.winfo_children() if isinstance(child,ttk.Scrollbar))
        root.tk.eval(str(bar.cget("command"))+f" moveto {fraction}")
    settle(root)
    return list(page.canvas.yview())


def nested_tk_wheel(root):
    modal=Dialog(root,"Nested scroll fixture",520,390)
    try:
        outside=ScrollPage(modal)
        outside.pack(fill="both",expand=True)
        outer_button=tk.Button(outside.body,text="Outer wheel target")
        outer_button.pack()
        slot=tk.Frame(outside.body,height=128)
        slot.pack(fill="x")
        slot.pack_propagate(False)
        inside=ScrollPage(slot,padding=4)
        inside.pack(fill="both",expand=True)
        label=tk.Label(inside.body,text="Inner wheel target")
        label.pack()
        inner_button=tk.Button(inside.body,text="Other inner target")
        inner_button.pack()
        for i in range(24):
            tk.Label(inside.body,text=f"Inner fixture {i}").pack()
            tk.Label(outside.body,text=f"Outer fixture {i}").pack()
        settle(root)
        def state():
            return {"outer":[outside.canvas.yview()[0],outside.wheel_remainder],
                    "inner":[inside.canvas.yview()[0],inside.wheel_remainder]}
        states=[state()]
        for widget in (label,outer_button,outer_button,inner_button):
            widget.event_generate("<MouseWheel>",delta=-60,x=3,y=3)
            settle(root)
            states.append(state())
        assert states[0]=={"outer":[0.0,0],"inner":[0.0,0]}
        assert states[1]=={"outer":[0.0,0],"inner":[0.0,-60]}
        assert states[2]=={"outer":[0.0,-60],"inner":[0.0,-60]}
        assert states[3]["outer"][0]>0 and states[3]["outer"][1]==0
        assert states[3]["inner"]==[0.0,-60]
        assert states[4]["outer"]==states[3]["outer"]
        assert states[4]["inner"][0]>0 and states[4]["inner"][1]==0
        return states
    finally:
        modal.destroy()


def certificate_info(path):
    if path is None or path.name!="fixture-good.crt":
        raise ValueError("Synthetic invalid certificate")
    return {}


def wheel_at(root,widget,page):
    page.canvas.yview_moveto(0)
    settle(root)
    before=list(page.canvas.yview())
    x,y,_,_=rect(widget)
    vx,vy,vw,vh=rect(page.canvas)
    assert vx<=x+3<vx+vw and vy<=y+3<vy+vh, (str(widget),rect(widget),rect(page.canvas))
    widget.event_generate("<MouseWheel>",delta=-120,x=3,y=3)
    settle(root)
    after=list(page.canvas.yview())
    if before[1]<1:
        assert after[0]>before[0], (str(widget),before,after)
    return {"before":before,"after":after}


def partial_wheel(root,page,first,second):
    page.canvas.yview_moveto(0)
    settle(root)
    assert page.wheel_remainder==0
    samples=[]
    for widget,delta in [(first,-30),(second,-30),(first,-30),(second,-30),
                         (first,-120),(second,60),(first,60),(second,45),(first,-45)]:
        widget.event_generate("<MouseWheel>",delta=delta,x=3,y=3)
        settle(root)
        samples.append({"delta":delta,"first_fraction":page.canvas.yview()[0],
                        "remainder":page.wheel_remainder})
    starts=[step["first_fraction"] for step in samples]
    assert [step["remainder"] for step in samples]==[-30,-60,-90,0,0,60,0,45,0]
    assert starts[:3]==[0.0]*3
    if page.canvas.yview()[1]<1 or any(starts):
        assert 0<starts[3]<starts[4]==starts[5]
        assert starts[6]<starts[5] and starts[6]==starts[7]==starts[8]
    return samples


def open_picker_wheel(root,selector,page):
    tkapp=root.tk
    selector.focus_force()
    tkapp.call("ttk::combobox::Post",str(selector))
    settle(root)
    popup=str(tkapp.call("ttk::combobox::PopdownWindow",str(selector)))
    listing=popup+".f.l"
    assert int(tkapp.call("winfo","ismapped",listing))
    def position():
        return list(tkapp.call(listing,"yview"))
    view=list(page.canvas.yview())
    remainder=page.wheel_remainder
    selected=selector.get()
    start=position()
    assert start[1]<1.0
    try:
        for delta in (-30,-30,-30,-30):
            tkapp.call("event","generate",listing,"<MouseWheel>","-delta",delta,"-x",3,"-y",3)
            settle(root)
        partial=position()
        tkapp.call("event","generate",listing,"<MouseWheel>","-delta",-120,"-x",3,"-y",3)
        settle(root)
        after=position()
        assert after[0]>partial[0], (start,partial,after)
        assert list(page.canvas.yview())==view
        assert page.wheel_remainder==remainder and selector.get()==selected
        return {"before":start,"after_four_partial":partial,"after_full":after,
                "background_before":view,"background_after":list(page.canvas.yview()),
                "selection_unchanged":True}
    finally:
        tkapp.call("ttk::combobox::Unpost",str(selector))
        settle(root)


class LocalSender:
    def __init__(self, hub, notify):
        self.thread=None

    def start(self, *args):
        pass


def setup(root):
    self=Mockup()
    self.root=root
    self.inputs={"Synthetic microphone":0}
    self.cfg={"host_mic":"Synthetic microphone"}
    self.running=False
    self.local_enabled=False
    self.session_connected=False
    self.join_prompted=False
    self.connected_target=("fixture.invalid","012345")
    self.room_devices=[]
    self.local_workers=[]
    self.card_devices=[]
    self.guest_id=None
    self.devices=[]
    self.events=SimpleNamespace(put=lambda *_:None)
    self.room_tools=SimpleNamespace(menu=lambda *args:None)
    self.worker=SimpleNamespace(muted=True)
    self.host=SimpleNamespace(hub=SimpleNamespace(code="012345",addresses=["192.0.2.10"],
                                                  engine=SimpleNamespace(thread=SimpleNamespace(is_alive=lambda:False)),
                                                  mixer=SimpleNamespace(devices={},snapshot=lambda:{"devices":self.devices})))
    self.messages=Messages(root)
    def unexpected_error(title, message, **kwargs):
        raise AssertionError(f"Unexpected fixture error [{title}]: {message}")
    self.messages.showerror=unexpected_error
    self.actions=[]
    for key in ("role","status","invite","name","mic","ca","output"):
        setattr(self,key,tk.StringVar(root,value={"role":"Guest","mic":"Synthetic microphone",
                                                "status":"Ready when you are."}.get(key,"")))
    for key in ("animation","startup","host_default","close_tray","startup_restore_mic","startup_tray","level_borders"):
        setattr(self,key,tk.BooleanVar(root,value=False))
    root.veyra_animation=self.animation
    for name in ("refresh_devices","save","change_startup","settings_changed","output_changed",
                 "set_delay","certificate_action","export_ca","delete_certificate","leave_room","toggle",
                 "remember_mic","toggle_code_visibility","copy_room_code","attach_tooltip","connect_host_microphone"):
        setattr(self,name,lambda *args,name=name:self.actions.append(name))
    self.ensure_host=lambda action:action()
    self.start_guest=lambda *args:self.actions.append("enter fixture")
    build_ui(self)
    self.build_settings()
    self.change_role()
    theme_env["apply"](self)
    settle(root)
    return self


def run(scale):
    root=tk.Tk()
    root.fixture_callback_errors=[]
    root.report_callback_exception=lambda kind,value,trace:root.fixture_callback_errors.append((kind.__name__,str(value)))
    try:
        root.title("Disposable Tk onboarding layout audit")
        root.tk.call("tk","scaling",scale)
        root.geometry("940x860+4+4")
        root.minsize(940,860)
        app=setup(root)
        data={"scale_requested":scale,"scale_actual":float(root.tk.call("tk","scaling")),
              "tk_patchlevel":root.tk.call("info","patchlevel"),"client_px":rect(root)[2:]}
        assert data["client_px"]==[940,860],data
        assert abs(data["scale_actual"]-scale)<0.02,data

        app.invite.set("012345")
        settle(root)
        dash=app.dashboard_page
        data["guest_help"]=wrapped(by_text(dash,"channel you trust"),dash.canvas)
        start_steps=keyboard_to(root,app.invite_entry,app.big)
        assert visible(app.big,dash.canvas)
        data["connect"]={"tab_steps":start_steps,**geometry(app.big,dash.canvas)}
        press_space(root,app.big)
        settle(root)
        assert "toggle" in app.actions, (app.big.cget("state"),root.bind_class("Button","<Key-space>"),root.focus_get())

        # Mirror the UI-only connected branch. No audio worker or room starts.
        app.session_connected=True
        app.host_panel.pack(fill="x",after=app.guest)
        app.mic_panel.pack(fill="x",before=app.big)
        app.mute_button.pack(side="left")
        app.leave_button.pack(side="right")
        dash.canvas.yview_moveto(0)
        settle(root)
        data["connected_view_before"]=list(dash.canvas.yview())
        steps=keyboard_to(root,app.big,app.mute_button)
        assert visible(app.mute_button,dash.canvas)
        data["mute"]={"tab_steps":steps,"scroll":list(dash.canvas.yview()),**geometry(app.mute_button,dash.canvas)}
        press_space(root,app.mute_button)
        settle(root)
        assert app.worker.muted is False
        data["leave"]={"tab_steps":keyboard_to(root,app.mute_button,app.leave_button),**geometry(app.leave_button,dash.canvas)}
        assert data["leave"]["visible"]

        app.tabs.select(app.settings_page)
        app.advanced_toggle()
        settle(root)
        settings=app.settings_page
        settings.canvas.yview_moveto(0)
        settle(root)
        data["settings_wheel"]=scroll(settings,root,"wheel")
        assert data["settings_wheel"][0]>0
        settings.canvas.yview_moveto(0)
        settle(root)
        first=app.settings.winfo_children()[3]
        steps=keyboard_to(root,first,app.certificate_button)
        assert visible(app.certificate_button,settings.canvas)
        press_space(root,app.certificate_button)
        settle(root)
        assert "certificate_action" in app.actions
        data["certificate_choose"]={"tab_steps":steps,**geometry(app.certificate_button,settings.canvas)}
        data["certificate_export"]={"tab_steps":keyboard_to(root,app.certificate_button,app.export_button),
                                    **geometry(app.export_button,settings.canvas)}
        assert data["certificate_export"]["visible"]
        before=list(settings.canvas.yview())
        app.export_button.event_generate("<MouseWheel>",delta=120,x=3,y=3)
        settle(root)
        after=list(settings.canvas.yview())
        assert after[0]<before[0]
        data["certificate_export_wheel"]={"before":before,"after":after}
        data["settings_scrollbar"]=scroll(settings,root,"bar")
        data["certificate_help"]=wrapped(by_text(app.advanced,"received through a channel"),settings.canvas)

        data["certificate_rows"]={}
        for selection in ("fixture-good.crt","fixture-invalid.crt",""):
            app.ca.set(selection)
            assert app.refresh_certificate() is (selection=="fixture-good.crt")
            settle(root)
            row=app.certificate_row
            shown=[app.certificate_button,app.export_button]
            if selection:shown.append(app.delete_certificate_button)
            result=[]
            for button in shown:
                app.settings_page.reveal(button)
                settle(root)
                result.append(geometry(button,settings.canvas))
            assert all(x["visible"] and x["widget"][2]>=x["requested"][0] for x in result)
            assert bool(app.delete_certificate_button.winfo_ismapped())==bool(selection)
            if selection:
                assert keyboard_to(root, app.export_button, app.delete_certificate_button)==1
                assert visible(app.delete_certificate_button,settings.canvas)
            data["certificate_rows"][selection or "none"]={"inline":app.certificate_layout[1],
                                                            "buttons":result}
        app.ca.set("fixture-good.crt")
        app.refresh_certificate()
        # Narrow only this fixture row to exercise fallback inside the real minimum window.
        app.certificate_row.pack_configure(padx=(460,0))
        settle(root)
        assert not app.certificate_layout[1]
        stacked=[]
        for button in (app.certificate_button,app.export_button,app.delete_certificate_button):
            settings.reveal(button)
            settle(root)
            stacked.append(geometry(button,settings.canvas))
        assert all(x["visible"] for x in stacked)
        assert len({x["widget"][1] for x in stacked})==3
        data["certificate_stacked_row"]={"row":rect(app.certificate_row),"buttons":stacked}
        app.certificate_row.pack_configure(padx=0)

        app.role.set("Host")
        app.session_connected=False
        app.leave_button.pack_forget()
        app.local_enabled=True
        app.devices=[dict(id=i,name=f"Fixture {i}",active=False,muted=False,level_db=-70) for i in range(3)]
        app.local_workers=[SimpleNamespace(id=0,thread=None)]
        app.change_role()
        app.tabs.select(dash)
        settle(root)
        host_mute=app.card_widgets[0][2]
        personal=host_mute.personal
        add=app.card_widgets[3][2]
        app.big.focus_force()
        settle(root)
        dash.canvas.yview_moveto(1)
        settle(root)
        before=geometry(host_mute.master,dash.canvas)
        steps=keyboard_to(root,app.big,host_mute)
        data["host_mute_card"]={"tab_steps":steps,"before":before,**geometry(host_mute.master,dash.canvas)}
        assert data["host_mute_card"]["visible"]
        data["host_personal_card"]={"tab_steps":keyboard_to(root,host_mute,personal),**geometry(personal.master,dash.canvas)}
        assert data["host_personal_card"]["visible"]
        data["host_add_card"]={"tab_steps":keyboard_to(root,personal,add),**geometry(add.master,dash.canvas)}
        assert data["host_add_card"]["visible"]
        app.slot_action(3)
        settle(root)
        by_text(root,"Microphone from another machine").invoke()
        settle(root)
        dialog=next(w for w in choices(root) if isinstance(w,Dialog))
        invite=next(w for w in choices(dialog) if isinstance(w,ScrollPage))
        assert visible(dialog.close_button,dialog.shell)
        underlying=list(dash.canvas.yview())
        data["host_label_wheel"]=wheel_at(root,by_text(invite,"Invite another machine"),invite)
        copy=[w for w in choices(invite) if isinstance(w,tk.Button)]
        data["host_button_wheel"]=wheel_at(root,copy[0],invite)
        underlying_remainder=dash.wheel_remainder
        data["host_partial_wheel"]=partial_wheel(root,invite,by_text(invite,"Invite another machine"),copy[0])
        assert list(dash.canvas.yview())==underlying
        assert dash.wheel_remainder==underlying_remainder
        data["host_invite_scrollbar"]=scroll(invite,root,"bar")
        data["host_invite_help"]=wrapped(by_text(invite,"already trusts"),invite.canvas)
        copy=[w for w in choices(invite) if isinstance(w,tk.Button)]
        assert len(copy)==2
        data["host_copy"]=[{"tab_steps":keyboard_to(root,dialog.close_button,w),**geometry(w,invite.canvas)}
                           for w in copy]
        assert all(x["visible"] for x in data["host_copy"])
        dialog.destroy()

        app.local_workers=[]
        app.host.hub.mixer.devices={device["id"]:device for device in app.devices}
        app.inputs.update({f"Synthetic alternative {i:02}":i+1 for i in range(30)})
        app.slot_action(3)
        settle(root)
        by_text(root,"Microphone from this machine").invoke()
        settle(root)
        dialog=next(w for w in choices(root) if isinstance(w,Dialog))
        local=next(w for w in choices(dialog) if isinstance(w,ScrollPage))
        selector=next(w for w in choices(local) if isinstance(w,ttk.Combobox))
        start=by_text(local,"START")
        data["local_picker_wheel"]=wheel_at(root,selector,local)
        assert selector.get()=="Synthetic microphone"
        data["closed_picker_partial_wheel"]=partial_wheel(root,local,selector,selector)
        assert selector.get()=="Synthetic microphone"
        data["open_picker_wheel"]=open_picker_wheel(root,selector,local)
        data["local_picker_start"]={"tab_steps":keyboard_to(root,selector,start),**geometry(start,local.canvas)}
        assert data["local_picker_start"]["visible"]
        press_space(root,start)
        assert app.local_enabled and isinstance(app.local_workers[-1],LocalSender) and not dialog.winfo_exists()
        data["main_picker_fixture"]={
            "registered_before_start":len(app.host.hub.mixer.devices),
            "device_source":"synthetic",
            "local_sender_stub_started":app.local_enabled,
            "modal_closed":not dialog.winfo_exists(),
        }

        app.session_connected=True
        app.confirm_microphone("fixture.invalid","012345")
        settle(root)
        dialog=next(w for w in choices(root) if isinstance(w,Dialog))
        selector=next(w for w in choices(dialog) if isinstance(w,ttk.Combobox))
        enter=by_text(dialog,"Enter room")
        cancel=by_text(dialog,"Cancel")
        data["enter"]={"tab_steps":keyboard_to(root,selector,enter),**geometry(enter,dialog)}
        data["cancel"]=geometry(cancel,dialog)
        assert data["enter"]["visible"] and data["cancel"]["visible"]
        press_space(root,enter)
        settle(root)
        assert "enter fixture" in app.actions

        errors=[]
        def inspect_prompt():
            try:
                dialog=next(w for w in choices(root) if isinstance(w,Dialog))
                page=next(w for w in choices(dialog) if isinstance(w,ScrollPage))
                no,yes=by_text(dialog,"No"),by_text(dialog,"Yes")
                prompt=by_text(page,"Your mic is muted")
                settle(root)
                data["muted_prompt"]=wrapped(prompt,page.canvas,fits=False)
                data["muted_prompt"]["top_scroll"]=list(page.canvas.yview())
                assert rect(prompt)[1]>=rect(page.canvas)[1]
                data["muted_prompt_label_wheel"]=wheel_at(root,prompt,page)
                data["muted_prompt"]["bottom_scroll"]=scroll(page,root,"bar")
                assert rect(prompt)[1]+rect(prompt)[3]<=rect(page.canvas)[1]+rect(page.canvas)[3]+1, (scale,rect(prompt),rect(page.canvas),page.canvas.cget("scrollregion"),page.canvas.yview())
                data["no"]={"tab_steps":keyboard_to(root,dialog.close_button,no),**geometry(no,dialog)}
                data["yes"]=geometry(yes,dialog)
                assert data["no"]["visible"] and data["yes"]["visible"]
                press_space(root,no)
                settle(root)
            except BaseException as error:
                errors.append(error)
                for widget in list(choices(root)):
                    if isinstance(widget,Dialog):widget.destroy()
        app.worker.muted=True
        app.room_devices=[{}]
        app.join_prompted=False
        root.after(30,inspect_prompt)
        timeout=root.after(5000,lambda:[w.destroy() for w in list(choices(root)) if isinstance(w,Dialog)])
        app.welcome_room()
        root.after_cancel(timeout)
        if errors:raise errors[0]
        assert app.worker.muted and "no" in data
        data["nested_wheel"]=nested_tk_wheel(root)
        return data
    finally:
        root.destroy()


if __name__=="__main__":
    evidence=[run(scale) for scale in (1.33,2.0,2.67)]
    print(json.dumps(evidence,indent=2))

"""Private local preview approvals. No socket, web view, clipboard or remote admin."""
import io
import tkinter as tk
from tkinter import messagebox,ttk
from PIL import Image,ImageTk
from studio import local_list,local_control,inspect_image,operator

class Console:
    def __init__(self,window):
        self.window=window
        window.title('Origen   /   Local preview approvals')
        window.geometry('970x680')
        window.minsize(760,510)
        bar=ttk.Frame(window,padding=12)
        bar.pack(fill='x')
        self.status=ttk.Label(bar,text='Loading…')
        self.status.pack(side='left')
        for text,fn in [('Pause and cancel all',self.stop),('Resume new requests',self.resume),('Refresh',self.refresh)]:
            ttk.Button(bar,text=text,command=fn).pack(side='right',padx=3)
        body=ttk.Frame(window,padding=12)
        body.pack(expand=True,fill='both')
        self.jobs=tk.Listbox(body,width=39,exportselection=False)
        self.jobs.pack(side='left',fill='y')
        self.jobs.bind('<<ListboxSelect>>',self.select)
        right=ttk.Frame(body,padding=(14,0))
        right.pack(side='left',expand=True,fill='both')
        self.info=ttk.Label(right,wraplength=420,justify='left')
        self.info.pack(anchor='w')
        buttons=ttk.Frame(right)
        buttons.pack(side='bottom',fill='x')
        self.share=ttk.Button(buttons,text='Release PNG once',command=self.release)
        self.deny=ttk.Button(buttons,text='Cancel request',command=self.cancel)
        self.deny.pack(side='left')
        self.share.pack(side='right')
        self.canvas=tk.Canvas(right,background='#131a25',highlightthickness=0)
        self.canvas.pack(fill='both',expand=True,pady=12)
        self.canvas.bind('<Configure>',self.paint)
        self.refresh()

    def clear(self):
        self.current=self.image=self.photo=None
        self.canvas.delete('all')
        self.info.configure(text='Select a job. Refresh to fetch new requests.')
        for b in (self.share,self.deny):b.configure(state='disabled')

    def refresh(self):
        self.clear()
        self.jobs.delete(0,'end')
        try:
            self.rows=local_list()
            state='Paused' if local_control('status')['paused'] else 'Accepting requests'
            self.status.configure(text=f'{state}   /   {len(self.rows)} recent jobs')
            for row in self.rows:
                self.jobs.insert('end',f"{row['id'][:8]}    {row['plan']['engine']}    {row['state']}")
        except Exception:self.status.configure(text='Unavailable. Check private state locally.')

    def select(self,event):
        self.clear()
        if not self.jobs.curselection():return
        r=self.rows[self.jobs.curselection()[0]]
        p=r['plan']
        self.info.configure(text=f"Client {r['client_tag']}    /    {p['engine']}    /    {p['shape']}    /    {p['size_mm']} mm    /    #{p['color']}\nJob {r['id']}\n{r.get('image_sha256',r['pin'])}")
        if r['state'] not in ('pending','claimed','review','released'):return
        self.current=r
        self.deny.configure(state='normal')
        if r['state']=='review':
            try:
                data=inspect_image(r['id'],r['image_sha256'])
                with Image.open(io.BytesIO(data),formats=['PNG']) as im:
                    if max(im.size)>1024:raise ValueError()
                    self.image=im.convert('RGB')
                self.paint()
                self.share.configure(state='normal')
            except Exception:self.clear()

    def paint(self,event=None):
        if self.image is None:return
        im=self.image.copy()
        im.thumbnail((max(1,self.canvas.winfo_width()),max(1,self.canvas.winfo_height())))
        self.photo=ImageTk.PhotoImage(im)
        self.canvas.delete('all')
        self.canvas.create_image(self.canvas.winfo_width()//2,self.canvas.winfo_height()//2,image=self.photo)

    def act(self,message,fn):
        if not messagebox.askyesno('Confirm local action',message,default='no'):return
        try:fn()
        except Exception:messagebox.showerror('Action refused','Check approval, expiry and current state.')
        self.refresh()

    def release(self):
        r=self.current
        if r and self.image is not None:
            self.act(f"Check share.png at full size for private details. Allow client {r['client_tag']} to collect this image and metrics once?",
                     lambda:operator('release',r['id'],r['image_sha256']))

    def cancel(self):
        r=self.current
        if r:self.act('Cancel this request?',lambda:operator('deny',r['id'],r['pin']))

    def stop(self):
        self.act('Cancel all outstanding previews and pause new ones? A running render can finish locally.',lambda:local_control('pause'))

    def resume(self):
        self.act('Allow new requests? Cancelled previews remain cancelled.',lambda:local_control('resume'))

if __name__=='__main__':
    window=tk.Tk()
    Console(window)
    window.mainloop()

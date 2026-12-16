import threading, queue
class TaskRunner:
    def __init__(self):
        self.events=queue.Queue(); self.cancel_event=threading.Event(); self.thread=None
    def start(self, tasks):
        if self.thread and self.thread.is_alive(): raise RuntimeError("Já existe uma operação em andamento.")
        self.cancel_event.clear()
        def work():
            total=len(tasks)
            for i,(label,fn) in enumerate(tasks,1):
                if self.cancel_event.is_set():
                    self.events.put(("cancelled",label,i,total)); break
                self.events.put(("start",label,i,total))
                try: result=fn(); self.events.put(("done",label,result,i,total))
                except Exception as exc: self.events.put(("error",label,str(exc),i,total))
            self.events.put(("finished",))
        self.thread=threading.Thread(target=work,daemon=True); self.thread.start()
    def cancel(self): self.cancel_event.set()

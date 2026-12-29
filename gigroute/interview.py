"""Launch three signed-in Chrome windows on a disposable local database."""
import sys
import secrets
import socket
import subprocess
import tempfile
import threading
import time
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import uvicorn
from gigroute import auth,company,database,web
from gigroute.config import DEMO_DATE, AREA_CENTERS


def main():
    with tempfile.TemporaryDirectory() as tmp, closing(socket.socket()) as sock:
        path = Path(tmp)/"preview.db"
        database.initialize(path)
        password = secrets.token_urlsafe(25)
        with closing(database.connect(path)) as db:
            admin = auth.bootstrap_admin(db,"admin@example.test",password)
            boss = auth.register(db,"company@example.test",password,"company","Kothrud Fresh",company_type="Food")
            cid = auth.account(db,boss)["company_id"]
            auth.review_company(db,admin,cid,"Approved")
            auth.register(db,"partner@example.test",password,"partner","Demo Rider",home_area="Kothrud",
                          preferred_shift="Morning",vehicle_type="Bicycle",minimum_expected_earnings=500,
                          maximum_travel_distance_km=10,fuel_cost_per_km=0)
            site = company.save_site(db,boss,"Kothrud Central","Kothrud",*AREA_CENTERS["Kothrud"],4)
            company.publish(db,boss,site,DEMO_DATE,"Morning",6,40,100,3,0,0,2,2,3)
        connect = database.connect
        sock.bind(("127.0.0.1",0))
        server = uvicorn.Server(uvicorn.Config(web.app,log_level="error"))
        with patch.object(database,"initialize",return_value=None),patch.object(database,"connect",side_effect=lambda:connect(path)):
            thread = threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
            thread.start()
            try:
                for _ in range(100):
                    if server.started:
                        break
                    time.sleep(.1)
                if not server.started:
                    raise RuntimeError("Demo server did not start")
                subprocess.run(["node", "interview.mjs", str(sock.getsockname()[1]), *sys.argv[1:]],
                               cwd=database.ROOT/"frontend", input=password, text=True, check=True)
            finally:
                server.should_exit=True
                thread.join(10)


if __name__=="__main__":
    main()

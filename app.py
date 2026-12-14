import os, sqlite3, hmac, secrets
from datetime import datetime,timedelta
from flask import Flask, request, session, redirect, render_template_string, abort
from werkzeug.security import generate_password_hash, check_password_hash
app=Flask(__name__)
app.secret_key=os.environ.get('SECRET_KEY',os.urandom(32))
app.config.update(SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Lax',SESSION_COOKIE_SECURE=bool(os.environ.get('RENDER')))
DB=os.environ.get('DB_PATH','barber.db')
def db():
 c=sqlite3.connect(DB,timeout=15); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON'); return c
with db() as c:
 c.executescript('''CREATE TABLE IF NOT EXISTS clientes(id INTEGER PRIMARY KEY,nombre TEXT NOT NULL,telefono TEXT NOT NULL,email TEXT); CREATE TABLE IF NOT EXISTS profesionales(id INTEGER PRIMARY KEY,nombre TEXT NOT NULL,especialidad TEXT NOT NULL,activo INTEGER DEFAULT 1); CREATE TABLE IF NOT EXISTS servicios(id INTEGER PRIMARY KEY,nombre TEXT NOT NULL,duracion INTEGER CHECK(duracion>0),precio REAL CHECK(precio>=0),activo INTEGER DEFAULT 1); CREATE TABLE IF NOT EXISTS citas(id INTEGER PRIMARY KEY,cliente INTEGER REFERENCES clientes(id),profesional INTEGER REFERENCES profesionales(id),servicio INTEGER REFERENCES servicios(id),inicio TEXT,fin TEXT,estado TEXT DEFAULT 'Programada');''')
with db() as c:
 c.execute('CREATE TABLE IF NOT EXISTS cuentas(id INTEGER PRIMARY KEY, profesional INTEGER UNIQUE REFERENCES profesionales(id), usuario TEXT UNIQUE COLLATE NOCASE NOT NULL, clave TEXT NOT NULL)')
FIELDS={'clientes':['nombre','telefono','email'],'profesionales':['nombre','especialidad','activo'],'servicios':['nombre','duracion','precio','activo']}
@app.before_request
def csrf():
 if 'csrf' not in session: session['csrf']=secrets.token_hex(32)
 if request.method=='POST' and not hmac.compare_digest(request.form.get('csrf',''),session['csrf']): abort(403)
HTML='''<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Barber & Beauty</title><style>*{box-sizing:border-box}body{margin:0;background:#111820;color:#eef2f4;font:16px system-ui}header{padding:24px;background:#19252e;border-bottom:1px solid #bda16a}main{max-width:1100px;margin:auto;padding:24px}h1{color:#e2c48b}nav{display:flex;flex-wrap:wrap;gap:12px}a{color:#e2c48b}section{background:#202c36;padding:22px;border-radius:16px;margin:18px 0;overflow:auto}input,select,button{padding:12px;border-radius:8px;border:1px solid #53616b;background:#121b23;color:white;margin:5px;max-width:100%}button{background:#e2c48b;color:#17212a;font-weight:bold;cursor:pointer}table{width:100%;border-collapse:collapse}td,th{padding:12px;text-align:left;border-bottom:1px solid #40505a}.error{color:#ffb5a7}label{display:inline-block}small{color:#b5c1c8}</style><header><h1>BARBER & BEAUTY</h1><small>Gestión profesional · Edición web independiente</small></header><main>{% if not logged %}<section><h2>Acceso al sistema</h2><form method="post"><select name="rol"><option value="admin">Administrador</option><option value="empleado">Empleado</option></select><input name="usuario" placeholder="Usuario (empleados)" autocomplete="username"><input type="password" name="password" placeholder="Contraseña" required><button>Ingresar</button></form></section>{% else %}<nav><strong>{{'Administrador' if session.rol=='admin' else 'Empleado'}}</strong>{% for x in (['agenda','clientes','profesionales','servicios','cuentas'] if session.rol=='admin' else ['agenda']) %}<a href="/{{x}}">{{x|capitalize}}</a>{% endfor %}<form method="post" action="/salir"><button>Salir</button></form></nav><h2>{{page|capitalize}}</h2>{% if page=='agenda' %}<section><form method="get"><input type="date" name="fecha" value="{{fecha}}"><button>Filtrar</button><a href="/agenda">Todas</a></form><h3>{{'Modificar' if edit else 'Nueva'}} cita</h3><form method="post"><input type="hidden" name="id" value="{{edit.id if edit else ''}}">{% for key,items in catalogs.items() %}<label>{{key}}<select name="{{key}}" required>{% for item in items %}<option value="{{item.id}}" {% if edit and edit[key]==item.id %}selected{% endif %}>{{item.nombre}}</option>{% endfor %}</select></label>{% endfor %}<input type="datetime-local" name="inicio" value="{{edit.inicio if edit else ''}}" required><button>Guardar cita</button></form></section>{% else %}<section><form method="get"><input name="q" placeholder="Buscar" value="{{q}}"><button>Buscar</button></form><form method="post"><input type="hidden" name="id" value="{{edit.id if edit else ''}}">{% for f in fields %}<label>{{f}}{% if f=='activo' %}<select name="activo"><option value="1">Activo</option><option value="0" {% if edit and not edit.activo %}selected{% endif %}>Inactivo</option></select>{% else %}<input name="{{f}}" value="{{edit[f] if edit else ''}}" {% if f!='email' %}required{% endif %} {% if f=='email' %}type="email"{% elif f in ['duracion','precio'] %}type="number" min="{{1 if f=='duracion' else 0}}" step="{{1 if f=='duracion' else '0.01'}}"{% endif %}>{% endif %}</label>{% endfor %}<button>Guardar</button></form></section>{% endif %}<section><table><thead><tr>{% for k in columns %}<th>{{k}}</th>{% endfor %}<th>Acciones</th></tr></thead><tbody>{% for r in rows %}<tr>{% for k in columns %}<td>{{r[k]}}</td>{% endfor %}<td>{% if session.rol=='admin' or r.estado=='Programada' %}<a href="?editar={{r.id}}">Editar</a>{% endif %}{% if page=='agenda' %}<form method="post" style="display:inline"><input type="hidden" name="cancelar" value="{{r.id}}">{% if r.estado=='Programada' %}<button>Cancelar</button><button name="atendida" value="{{r.id}}">Atendida</button>{% endif %}</form>{% endif %}</td></tr>{% endfor %}</tbody></table></section>{% endif %}<p class="error">{{error}}</p></main></html>'''
HTML=HTML.replace('<form method="post">','<form method="post"><input type="hidden" name="csrf" value="{{session.csrf}}">').replace('<form method="post" style="display:inline">','<form method="post" style="display:inline"><input type="hidden" name="csrf" value="{{session.csrf}}">').replace('<form method="post" action="/salir">','<form method="post" action="/salir"><input type="hidden" name="csrf" value="{{session.csrf}}">')
@app.route('/login',methods=['GET','POST'])
def login():
 error=''; password=os.environ.get('ADMIN_PASSWORD')
 if request.method=='POST':
  if request.form.get('rol','admin')=='admin':
   if password and hmac.compare_digest(request.form.get('password','').encode(),password.encode()):
    session.clear(); session.update(ok=True,rol='admin'); return redirect('/agenda')
  else:
   with db() as c:
    a=c.execute('SELECT a.* FROM cuentas a JOIN profesionales p ON p.id=a.profesional WHERE a.usuario=? AND p.activo=1',(request.form.get('usuario','').strip(),)).fetchone()
   if a and check_password_hash(a['clave'],request.form.get('password','')):
    session.clear(); session.update(ok=True,rol='empleado',pid=a['profesional'],aid=a['id'],version=a['clave'][-32:]); return redirect('/agenda')
  error='Contraseña incorrecta o servidor sin configurar.'
 return render_template_string(HTML,logged=False,error=error)
@app.route('/salir',methods=['POST'])
def salir(): session.clear(); return redirect('/login')
@app.route('/')
def home(): return redirect('/agenda')
@app.route('/cuentas',methods=['GET','POST'])
def cuentas():
 if session.get('rol')!='admin': abort(403)
 error=''
 with db() as c:
  if request.method=='POST':
   try:
    pid=int(request.form['profesional']); user=request.form['usuario'].strip(); pw=request.form['password']
    if not user or len(pw)<12: raise ValueError('Usuario obligatorio y contraseña de al menos 12 caracteres.')
    c.execute('INSERT INTO cuentas(profesional,usuario,clave) VALUES(?,?,?) ON CONFLICT(profesional) DO UPDATE SET usuario=excluded.usuario,clave=excluded.clave',(pid,user,generate_password_hash(pw)))
    return redirect('/cuentas')
   except (ValueError,sqlite3.Error,KeyError): error='Datos inválidos, usuario duplicado o contraseña demasiado corta.'
  ps=c.execute('SELECT p.id,p.nombre,a.usuario FROM profesionales p LEFT JOIN cuentas a ON a.profesional=p.id WHERE p.activo=1').fetchall()
 return render_template_string(HTML.split('<main>')[0]+'''<main><a href="/agenda">Volver a agenda</a><h2>Cuentas de empleados</h2><section><form method="post"><input type="hidden" name="csrf" value="{{session.csrf}}"><select name="profesional" required>{% for p in ps %}<option value="{{p.id}}">{{p.nombre}} — {{p.usuario or 'Sin cuenta'}}</option>{% endfor %}</select><input name="usuario" required placeholder="Usuario"><input name="password" type="password" minlength="12" required placeholder="Nueva contraseña"><button>Crear o actualizar cuenta</button></form><p>{{error}}</p></section></main>''',ps=ps,error=error)
@app.route('/<page>',methods=['GET','POST'])
def panel(page):
 if not session.get('ok') or session.get('rol') not in ('admin','empleado'): return redirect('/login')
 pid=session.get('pid') if session['rol']=='empleado' else None
 if pid is not None:
  with db() as c:
   a=c.execute('SELECT a.clave FROM cuentas a JOIN profesionales p ON p.id=a.profesional WHERE a.id=? AND a.profesional=? AND p.activo=1',(session.get('aid'),pid)).fetchone()
  if not a or a['clave'][-32:]!=session.get('version'): session.clear(); return redirect('/login')
  if page!='agenda': abort(403)
 if page not in (*FIELDS,'agenda'): abort(404)
 error=''; q=request.args.get('q',''); fecha=request.args.get('fecha',''); edit=None
 with db() as c:
  if request.method=='POST':
   try:
    c.execute('BEGIN IMMEDIATE'); f=request.form; ident=f.get('id') or None
    if page=='agenda':
     target=f.get('atendida') or f.get('cancelar') or ident
     if pid is not None and target and not c.execute("SELECT id FROM citas WHERE id=? AND profesional=? AND estado='Programada'",(target,pid)).fetchone(): abort(403)
     if f.get('atendida') or f.get('cancelar'):
      c.execute("UPDATE citas SET estado=? WHERE id=? AND estado='Programada'",('Atendida' if f.get('atendida') else 'Cancelada',target))
     else:
      if pid is not None and str(pid)!=f.get('profesional'): abort(403)
      start=datetime.fromisoformat(f['inicio']); inicio=start.isoformat(timespec='minutes'); s=c.execute('SELECT duracion FROM servicios WHERE id=? AND activo=1',(f['servicio'],)).fetchone(); p=c.execute('SELECT id FROM profesionales WHERE id=? AND activo=1',(f['profesional'],)).fetchone()
      if not s or not p: raise ValueError('Seleccione servicio y profesional activos.')
      fin=(start+timedelta(minutes=s[0])).isoformat(timespec='minutes')
      if c.execute("SELECT id FROM citas WHERE profesional=? AND estado NOT IN ('Cancelada','Ausente') AND inicio<? AND fin>? AND id!=?",(f['profesional'],fin,inicio,ident or 0)).fetchone(): raise ValueError('El profesional ya tiene una cita en ese horario.')
      vals=(f['cliente'],f['profesional'],f['servicio'],inicio,fin)
      if ident: c.execute('UPDATE citas SET cliente=?,profesional=?,servicio=?,inicio=?,fin=? WHERE id=?',(*vals,ident))
      else: c.execute('INSERT INTO citas(cliente,profesional,servicio,inicio,fin) VALUES(?,?,?,?,?)',vals)
    else:
     fields=FIELDS[page]; vals=[f.get(k,'').strip() for k in fields]
     if any(not v for k,v in zip(fields,vals) if k!='email'): raise ValueError('Complete los campos obligatorios.')
     if ident: c.execute(f'UPDATE {page} SET '+','.join(k+'=?' for k in fields)+' WHERE id=?',(*vals,ident))
     else: c.execute(f'INSERT INTO {page}('+','.join(fields)+') VALUES('+','.join('?' for k in fields)+')',vals)
    c.commit(); return redirect('/'+page)
   except (ValueError,sqlite3.Error,KeyError) as e: c.rollback(); error=str(e) if isinstance(e,ValueError) else 'Datos inválidos o no disponibles.'
  table='citas' if page=='agenda' else page
  if request.args.get('editar'): edit=c.execute(f'SELECT * FROM {table} WHERE id=?',(request.args['editar'],)).fetchone()
  if pid is not None and edit and (edit['profesional']!=pid or edit['estado']!='Programada'): abort(403)
  catalogs={}
  if page=='agenda':
   for key,t in [('cliente','clientes'),('profesional','profesionales'),('servicio','servicios')]: catalogs[key]=c.execute('SELECT * FROM '+t+(' WHERE activo=1' if t!='clientes' else '')).fetchall()
   if pid is not None: catalogs['profesional']=[p for p in catalogs['profesional'] if p['id']==pid]
   rows=c.execute('SELECT a.id,b.nombre AS cliente,p.nombre AS profesional,s.nombre AS servicio,a.inicio,a.fin,a.estado FROM citas a JOIN clientes b ON a.cliente=b.id JOIN profesionales p ON a.profesional=p.id JOIN servicios s ON a.servicio=s.id WHERE a.inicio LIKE ? AND (? IS NULL OR a.profesional=?) ORDER BY a.inicio',(fecha+'%',pid,pid)).fetchall(); columns=['cliente','profesional','servicio','inicio','fin','estado']
  else:
   columns=FIELDS[page]; rows=c.execute(f'SELECT * FROM {page} WHERE nombre LIKE ?'+(' OR telefono LIKE ?' if page=='clientes' else ''),('%'+q+'%',)* (2 if page=='clientes' else 1)).fetchall()
 return render_template_string(HTML,logged=True,page=page,rows=rows,columns=columns,fields=FIELDS.get(page,[]),catalogs=catalogs,edit=edit,error=error,q=q,fecha=fecha)
if __name__=='__main__': app.run(host='127.0.0.1',port=8000)

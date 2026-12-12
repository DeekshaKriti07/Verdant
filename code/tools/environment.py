import importlib.metadata,json,os,shutil,sys
packages=['pydantic','pytest','pandas','Pillow','imageio-ffmpeg','openai','python-dotenv']
versions={}
for p in packages:
    try:versions[p]=importlib.metadata.version(p)
    except importlib.metadata.PackageNotFoundError:versions[p]=None
print(json.dumps({'python':sys.version.split()[0],'executable':sys.executable,'packages':versions,'system_ffmpeg':shutil.which('ffmpeg'),'GROQ_API_KEY_present':bool(os.environ.get('GROQ_API_KEY'))},indent=2))

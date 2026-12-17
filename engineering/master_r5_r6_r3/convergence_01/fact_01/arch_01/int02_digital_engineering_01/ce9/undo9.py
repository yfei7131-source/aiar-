from base9 import *
def return_patch():
 scope9()
 env=dict(os.environ,GIT_INDEX_FILE=str(temp/'patch.index'))
 def exe(*a,input=None):return sp.check_output(['git',*a],cwd=root,env=env,input=input)
 exe('read-tree',P)
 exe('add','--',scope+'/ecad')
 t=exe('write-tree').decode().strip()
 delta=exe('diff','--binary','--full-index','--no-renames',t,P,'--',scope+'/ecad')
 assert delta.count(b'diff --git ')==7
 exe('apply','--cached','--check','--whitespace=nowarn','-',input=delta)
 exe('apply','--cached','--whitespace=nowarn','-',input=delta)
 orig=exe('write-tree').decode().strip()
 assert orig==exe('rev-parse',P+'^{tree}').decode().strip()
 emit('reverse.patch',delta)
 put('rollback.json',dict(before=t,after=orig,paths=7,rollback='Only for isolated C review, clean originals and no subsequent edits. git apply --check --binary then git apply --binary from root on a copy. Never rewind the branch.',trial='Private detached temporary index. Exact P tree after rollback.',patch=info(delta)))

if __name__=='__main__':return_patch()

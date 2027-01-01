
(() => {
  const $ = id => document.getElementById(id);
  const api = async (url, data={}) => {
    const r = await fetch(url, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)});
    const j = await r.json();
    if (!r.ok) throw new Error(j.error || 'Request failed');
    return j;
  };

  let authMode='login', user=null, currentPage='home';
  const games={head:new Chess(),analysis:new Chess(),puzzle:new Chess()};
  const histories={head:[],analysis:[],puzzle:[]};
  let flipped={head:false,analysis:false,puzzle:false};

  const puzzles=[
    {fen:'r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 2 3',solution:'f3g5'},
    {fen:'rnbqkbnr/ppp2ppp/8/3pp3/3PP3/8/PPP2PPP/RNBQKBNR w KQkq - 0 3',solution:'d4e5'},
    {fen:'r1bqk1nr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 2 3',solution:'f3g5'}
  ];

  let puzzleIndex=0,puzzleSolved=false;
  let engine=null,engineReady=false,engineWanted=false;
  let engineLines=2;
  let enginePositionFen='';
  let latestLines={};

  function showPage(name){
    currentPage=name;
    document.querySelectorAll('.page').forEach(p=>p.classList.toggle('active',p.id==='page-'+name));
    document.querySelectorAll('.nav').forEach(b=>b.classList.toggle('active',b.dataset.page===name));
    $('sidebar').classList.remove('open');
    renderAll();
    if(name==='analysis'&&engineWanted)startAnalysis();
  }

  document.querySelectorAll('.nav').forEach(b=>b.addEventListener('click',()=>showPage(b.dataset.page)));
  document.querySelectorAll('[data-go]').forEach(b=>b.addEventListener('click',()=>showPage(b.dataset.go)));
  $('menu-toggle').onclick=()=>$('sidebar').classList.toggle('open');

  function renderBoard(id,game,key,statusId){
    const el=$(id);
    if(!el)return;
    el.innerHTML='';
    const matrix=game.board();

    for(let rr=0;rr<8;rr++)for(let cc=0;cc<8;cc++){
      const row=flipped[key]?7-rr:rr,col=flipped[key]?7-cc:cc;
      const sq='abcdefgh'[col]+(8-row);
      const div=document.createElement('div');
      div.className='square '+((row+col)%2===0?'light':'dark');

      if(game._selected===sq)div.classList.add('selected');
      const p=matrix[row][col];

      if(p){
        const span=document.createElement('span');
        span.className='piece '+(p.color==='w'?'white-piece':'black-piece');
        span.textContent=({wk:'♔',wq:'♕',wr:'♖',wb:'♗',wn:'♘',wp:'♙',bk:'♚',bq:'♛',br:'♜',bb:'♝',bn:'♞',bp:'♟'})[p.color+p.type];
        div.appendChild(span);
      }

      if(game._selected){
        const legal=game.moves({square:game._selected,verbose:true});
        if(legal.some(m=>m.to===sq)){
          const hint=document.createElement('i');
          hint.className=p?'capture-hint':'legal-dot';
          div.appendChild(hint);
        }
      }

      div.onclick=()=>onSquare(game,key,sq);
      el.appendChild(div);
    }

    if(statusId){
      $(statusId).textContent=game.game_over()?(game.in_checkmate()?'Checkmate!':'Game drawn'):game.turn()==='w'?'White to move':'Black to move';
    }
  }

  function onSquare(game,key,sq){
    if(game._selected){
      const move=game.move({from:game._selected,to:sq,promotion:'q'});
      if(move){
        histories[key].push(move);
        game._selected=null;
        renderAll();
        if(key==='head')updateMoveList();
        if(key==='puzzle')checkPuzzle(move);
        if(key==='analysis')positionChanged();
        return;
      }
    }

    const p=game.get(sq);
    game._selected=p&&p.color===game.turn()?sq:null;
    renderAll();
  }

  function updateMoveList(){
    const el=$('move-list'),moves=histories.head;
    if(!moves.length){el.textContent='Moves will appear here.';return}
    el.innerHTML='';

    for(let i=0;i<moves.length;i+=2){
      const line=document.createElement('div');
      line.textContent=(Math.floor(i/2)+1)+'. '+moves[i].san+(moves[i+1]?'   '+moves[i+1].san:'');
      el.appendChild(line);
    }
  }

  function renderAll(){
    if(currentPage==='head')renderBoard('chessboard',games.head,'head','game-status');

    if(currentPage==='analysis'){
      renderBoard('analysis-board',games.analysis,'analysis','analysis-status');
      $('fen-input').value=games.analysis.fen();
    }

    if(currentPage==='puzzles')renderBoard('puzzle-board',games.puzzle,'puzzle','puzzle-status');
  }

  $('new-game').onclick=()=>{
    games.head.reset();histories.head=[];games.head._selected=null;
    updateMoveList();renderAll();
  };

  $('undo-move').onclick=()=>{
    games.head.undo();histories.head.pop();games.head._selected=null;
    updateMoveList();renderAll();
  };

  $('flip-board').onclick=()=>{flipped.head=!flipped.head;renderAll()};

  $('resign').onclick=()=>{
    const winner=games.head.turn()==='w'?'Black':'White';
    $('game-status').textContent=winner+' wins by resignation';
    if(user)api('/api/game-finished',{result:'win'}).catch(()=>{});
  };

  $('analysis-reset').onclick=()=>{
    games.analysis.reset();histories.analysis=[];renderAll();positionChanged();
  };

  $('analysis-undo').onclick=()=>{
    if(games.analysis.undo())histories.analysis.pop();
    games.analysis._selected=null;renderAll();positionChanged();
  };

  $('analysis-flip').onclick=()=>{
    flipped.analysis=!flipped.analysis;renderAll();
  };

  $('load-fen').onclick=()=>{
    try{
      const g=new Chess($('fen-input').value.trim());
      games.analysis.load(g.fen());
      histories.analysis=[];
      $('fen-error').textContent='';
      renderAll();
      positionChanged();
    }catch(e){
      $('fen-error').textContent='That FEN position is not valid.';
    }
  };

  function loadPuzzle(){
    puzzleIndex=(puzzleIndex+1)%puzzles.length;
    const p=puzzles[puzzleIndex];
    games.puzzle.load(p.fen);
    histories.puzzle=[];
    games.puzzle._selected=null;
    puzzleSolved=false;
    $('puzzle-message').textContent='Find the best move!';
    renderAll();
  }

  $('new-puzzle').onclick=loadPuzzle;

  function checkPuzzle(move){
    if(move.from+move.to===puzzles[puzzleIndex].solution){
      puzzleSolved=true;
      $('puzzle-message').textContent='Correct! Great find. Try another puzzle.';
      if(user)api('/api/puzzle-solved').then(refreshMe).catch(()=>{});
    }else{
      $('puzzle-message').textContent='Not quite. Try another move or load the next puzzle.';
      games.puzzle.undo();
      histories.puzzle.pop();
      renderAll();
    }
  }

  // STOCKFISH ENGINE PANEL

  function createEnginePanel(){
    const panel=document.createElement('section');
    panel.className='settings-card engine-panel';

    panel.innerHTML=`
      <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;">
        <h3 style="margin:0;">Stockfish analysis</h3>
        <button type="button" id="engine-settings-toggle" class="secondary-btn" aria-label="Stockfish settings" title="Engine settings">⚙️</button>
      </div>

      <div id="engine-settings-menu" style="display:none;margin-top:12px;padding:12px;border:1px solid var(--border-color,#8885);border-radius:10px;">
        <label for="engine-line-count" style="display:block;margin-bottom:8px;">Number of engine lines</label>
        <select id="engine-line-count" style="padding:8px;border-radius:6px;width:100%;">
          <option value="1">1 line</option>
          <option value="2" selected>2 lines</option>
          <option value="3">3 lines</option>
        </select>
      </div>

      <p class="muted">Analyse the current position with Stockfish running in your browser.</p>

      <div class="board-controls">
        <button type="button" class="primary-btn" id="engine-start">Start analysis</button>
        <button type="button" class="secondary-btn" id="engine-stop">Stop</button>
      </div>

      <p class="muted" id="engine-status" role="status">Engine not started.</p>

      <p>Evaluation: <strong id="engine-eval">—</strong></p>
      <p>Best move: <strong id="engine-best">—</strong></p>
      <p>Depth: <strong id="engine-depth">—</strong></p>

      <div style="margin-top:14px;">
        <h4 style="margin-bottom:10px;">Principal variations</h4>
        <div id="engine-lines">
          <p class="muted">Start analysis to see engine lines.</p>
        </div>
      </div>
    `;

    $('fen-error').parentElement.appendChild(panel);

    $('engine-start').onclick=()=>{
      engineWanted=true;
      startAnalysis();
    };

    $('engine-stop').onclick=()=>{
      engineWanted=false;
      if(engine)engine.postMessage('stop');
      setStatus('Analysis stopped.');
    };

    $('engine-settings-toggle').onclick=()=>{
      const menu=$('engine-settings-menu');
      menu.style.display=menu.style.display==='none'?'block':'none';
    };

    $('engine-line-count').value=String(engineLines);

    $('engine-line-count').onchange=e=>{
      engineLines=Math.max(1,Math.min(3,Number(e.target.value)||1));

      if(engineReady&&currentPage==='analysis'&&engineWanted){
        runSearch();
      }
    };
  }

  function setStatus(message){
    const el=$('engine-status');
    if(el)el.textContent=message;
  }

  function ensureEngine(){
    if(engine)return;

    setStatus('Loading Stockfish…');

    try{
      engine=new Worker('/static/stockfish-19-lite-single.js');

      engine.onmessage=e=>handleEngineMessage(String(e.data||''));

      engine.onerror=()=>{
        engineReady=false;
        setStatus('Stockfish failed to load. Check that the JS and WASM files are both in static/.');
      };

      engine.postMessage('uci');
    }catch(e){
      setStatus('Your browser could not start the Stockfish worker.');
    }
  }

  function uciLineToSan(fen,uciMoves){
    try{
      const temp=new Chess(fen);
      const sanMoves=[];

      for(const uci of uciMoves){
        if(!uci||uci.length<4)break;

        const move={
          from:uci.substring(0,2),
          to:uci.substring(2,4)
        };

        if(uci.length>4)move.promotion=uci[4];

        const result=temp.move(move);
        if(!result)break;

        sanMoves.push(result.san);
      }

      return sanMoves.join(' ');
    }catch(e){
      return uciMoves.join(' ');
    }
  }

  function formatEvaluation(type,value){
    const n=Number(value);

    if(type==='mate')return 'Mate in '+n;

    return (n>=0?'+':'')+(n/100).toFixed(2);
  }

  function renderEngineLines(){
    const container=$('engine-lines');
    if(!container)return;

    container.innerHTML='';

    for(let i=1;i<=engineLines;i++){
      const line=latestLines[i];

      const card=document.createElement('div');
      card.style.cssText='padding:10px;margin-bottom:8px;border:1px solid var(--border-color,#8885);border-radius:8px;';

      const heading=document.createElement('strong');
      heading.textContent='Line '+i+(line?' — '+line.evaluation:'');
      card.appendChild(heading);

      const moves=document.createElement('p');
      moves.style.cssText='margin:6px 0 0;line-height:1.5;';
      moves.textContent=line&&line.moves?line.moves:'Waiting for engine…';
      card.appendChild(moves);

      container.appendChild(card);
    }
  }

  function handleEngineMessage(line){
    if(line==='uciok'){
      engine.postMessage('setoption name MultiPV value '+engineLines);
      engine.postMessage('isready');
      return;
    }

    if(line==='readyok'){
      engineReady=true;
      setStatus('Stockfish ready.');

      if(currentPage==='analysis'&&engineWanted)runSearch();
      return;
    }

    if(line.startsWith('info ')){
      const d=line.match(/\bdepth\s+(\d+)/);
      const mp=line.match(/\bmultipv\s+(\d+)/);
      const s=line.match(/\bscore\s+(cp|mate)\s+(-?\d+)/);
      const pv=line.match(/\bpv\s+(.+)/);

      if(d)$('engine-depth').textContent=d[1];

      if(s){
        const evaluation=formatEvaluation(s[1],s[2]);

        if(!mp||Number(mp[1])===1){
          $('engine-eval').textContent=evaluation;
        }

        const index=mp?Number(mp[1]):1;

        if(index<=engineLines){
          const uciMoves=pv?pv[1].trim().split(/\s+/):[];

          latestLines[index]={
            evaluation,
            moves:uciLineToSan(enginePositionFen,uciMoves)
          };

          renderEngineLines();

          if(index===1&&uciMoves.length){
            $('engine-best').textContent=uciLineToSan(enginePositionFen,[uciMoves[0]]);
          }
        }
      }

      return;
    }

    if(line.startsWith('bestmove ')){
      const uci=line.split(/\s+/)[1];

      if(uci&&uci!=='(none)'){
        $('engine-best').textContent=uciLineToSan(enginePositionFen,[uci]);
      }else{
        $('engine-best').textContent='No legal move';
      }

      setStatus('Analysis complete.');
    }
  }

  function runSearch(){
    if(!engine||!engineReady||currentPage!=='analysis')return;

    engine.postMessage('stop');
    engine.postMessage('setoption name MultiPV value '+engineLines);

    enginePositionFen=games.analysis.fen();
    latestLines={};

    $('engine-eval').textContent='—';
    $('engine-best').textContent='Thinking…';
    $('engine-depth').textContent='—';

    renderEngineLines();

    setStatus('Analysing current position…');

    engine.postMessage('position fen '+enginePositionFen);
    engine.postMessage('go depth 16');
  }

  function startAnalysis(){
    engineWanted=true;
    ensureEngine();

    if(engineReady)runSearch();
  }

  function positionChanged(){
    if(engineReady&&currentPage==='analysis'&&engineWanted)runSearch();
  }

  // ACCOUNT

  async function refreshMe(){
    try{
      const r=await fetch('/api/me');
      const j=await r.json();
      user=j.logged_in?j:null;

      $('user-label').textContent=user?user.username:'Guest';
      $('auth-open').textContent=user?'Account':'Log in';

      if(user){
        $('games-played').textContent=j.stats.games_played||0;
        $('games-won').textContent=j.stats.games_won||0;
        $('puzzles-solved').textContent=j.stats.puzzles_solved||0;
        $('best-streak').textContent=j.stats.best_streak||0;
        setTheme(j.theme||'classic');
      }else{
        $('games-played').textContent='0';
        $('games-won').textContent='0';
        $('puzzles-solved').textContent='0';
        $('best-streak').textContent='0';
      }
    }catch(e){
      console.error(e);
    }
  }

  function setTheme(theme){
    const themes={
      classic:['#eedab5','#b58863'],
      blue:['#d5e4f2','#7196ba'],
      dark:['#aeb5c0','#505968']
    };

    const t=themes[theme]||themes.classic;

    document.documentElement.style.setProperty('--light',t[0]);
    document.documentElement.style.setProperty('--dark',t[1]);

    document.querySelectorAll('.theme-choice').forEach(b=>b.classList.toggle('active',b.dataset.theme===theme));
  }

  document.querySelectorAll('.theme-choice').forEach(b=>b.onclick=async()=>{
    setTheme(b.dataset.theme);
    if(user)try{
      await api('/api/settings',{theme:b.dataset.theme});
    }catch(e){}
  });

  function openAuth(){
    $('auth-modal').classList.add('open');
    $('auth-error').textContent='';
  }

  function closeAuth(){
    $('auth-modal').classList.remove('open');
  }

  $('auth-open').onclick=openAuth;
  $('settings-auth').onclick=openAuth;
  $('auth-close').onclick=closeAuth;

  $('auth-modal').onclick=e=>{
    if(e.target===$('auth-modal'))closeAuth();
  };

  document.querySelectorAll('[data-auth-mode]').forEach(b=>b.onclick=()=>{
    authMode=b.dataset.authMode;

    document.querySelectorAll('[data-auth-mode]').forEach(x=>x.classList.toggle('active',x===b));

    $('auth-title').textContent=authMode==='login'?'Welcome back':'Create your account';
    $('auth-submit').textContent=authMode==='login'?'Log in':'Create account';
    $('auth-error').textContent='';
  });

  $('auth-submit').onclick=async()=>{
    try{
      await api('/api/'+authMode,{
        username:$('auth-username').value,
        password:$('auth-password').value
      });

      $('auth-error').textContent='';
      closeAuth();
      await refreshMe();
    }catch(e){
      $('auth-error').textContent=e.message;
    }
  };

  $('logout').onclick=async()=>{
    try{
      await api('/api/logout');
    }catch(e){}

    await refreshMe();
  };

  createEnginePanel();
  refreshMe();
  renderAll();
})();

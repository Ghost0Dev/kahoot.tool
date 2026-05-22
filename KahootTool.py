import asyncio, random, sys, os, httpx, json, logging
import kahoot.client, kahoot.packets.impl.login, kahoot.constants
from kahoot import KahootClient
from colorama import init, Fore, Style

init(autoreset=True)

try:
    with open("useragents.txt", "r") as f:
        user_agents = [line.strip() for line in f if line.strip()]
except:
    user_agents = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:130.0) Gecko/20100101 Firefox/130.0"
    ]

async def get_answers(quiz_id):
    if not quiz_id or len(quiz_id) < 10: return None
    try:
        async with httpx.AsyncClient() as c:
            r = await c.get(f"https://play.kahoot.it/rest/kahoots/{quiz_id}", timeout=10)
            if r.status_code == 200:
                data = r.json()
                results = {}
                for i, q in enumerate(data.get("questions", [])):
                    correct_indices = []
                    choices = q.get("choices", [])
                    for idx, choice in enumerate(choices):
                        if choice.get("answer") is True or choice.get("correct") is True:
                            correct_indices.append(idx)
                    results[i] = correct_indices if correct_indices else [0]
                return results
    except: pass
    return None

async def create_bot(pin, name, answers, delay_range, auto_answer, correct_pct, verbose=False):
    ua = random.choice(user_agents)
    kahoot.constants.USER_AGENT = ua
    kahoot.client.USER_AGENT = ua
    kahoot.packets.impl.login.USER_AGENT = ua
    
    bot = KahootClient()
    last_q = -1 
    
    async def handle_answer_logic(q_idx, get_ready_time=0):
        nonlocal last_q
        if q_idx <= last_q: return 
        last_q = q_idx
        
        try:
            if get_ready_time > 0:
                await asyncio.sleep((get_ready_time / 1000.0) + 0.05)
            
            wait_time = random.uniform(*delay_range)
            await asyncio.sleep(wait_time)
            
            is_correct = False
            if answers and q_idx in answers:
                correct_list = answers[q_idx]
                if random.random() * 100 <= correct_pct:
                    choice = random.choice(correct_list)
                    is_correct = True
                else:
                    wrong_ones = [c for c in range(4) if c not in correct_list]
                    choice = random.choice(wrong_ones if wrong_ones else [0])
            else:
                choice = random.randint(0, 3)

            status_text = "[CORRECT]" if is_correct else "[WRONG  ]"
            if not answers: status_text = "[RANDOM ]"
            
            answer_packet = {
                "id": 45,
                "type": "message",
                "gameid": int(pin),
                "host": "kahoot.it",
                "content": json.dumps({
                    "type": "quiz",
                    "choice": int(choice),
                    "questionIndex": int(q_idx),
                    "meta": {"lag": random.randint(20, 80)}
                })
            }
            
            if bot.client:
                await bot.client.publish('/service/controller', answer_packet)
                color = Fore.GREEN if is_correct else (Fore.RED if answers else Fore.WHITE)
                print(Fore.MAGENTA + f"{color}{status_text} " + Fore.WHITE + f"{name:<12} | Q{q_idx+1} | Sent {choice}")
            
        except Exception:
            pass

    async def patched_handle_message(game_pin, message):
        try:
            m_type = message.get("type")
            if m_type == "status" and message.get("status") == "ACTIVE":
                print(Fore.WHITE + f"[+] {name:<12} | Status: OK")
            
            elif m_type == "loginResponse":
                await bot._handle_login_response(game_pin)
            
            if auto_answer:
                q_idx = None
                get_ready = 0
                if "questionIndex" in message:
                    q_idx = message["questionIndex"]
                if "content" in message:
                    content = message["content"]
                    if isinstance(content, str):
                        try: content = json.loads(content)
                        except: pass
                    if isinstance(content, dict):
                        if q_idx is None:
                            q_idx = content.get("questionIndex") or content.get("gameBlockIndex")
                        get_ready = content.get("getReadyTimeRemaining") or 0
                
                if q_idx is not None:
                    asyncio.create_task(handle_answer_logic(int(q_idx), get_ready))

        except Exception as e:
            if verbose: print(Fore.RED + f"[DEBUG] {name} Msg Handler: {e}")

    bot._handle_message = patched_handle_message

    try:
        await bot.join_game(int(pin), name)
    except: pass

async def start_tool(data):
    pin = int(data['pin'])
    name = data['name']
    count = int(data['count'])
    ans_data = await get_answers(data.get('quiz_id'))
    
    correct_pct = float(data.get('success_rate', 100))
    auto_ans = True
    ans_delay = (float(data.get('delay_min', 0.2)), float(data.get('delay_max', 0.8)))
    join_delay = float(data.get('join_delay', 0.05))
    
    print(f"\n{Fore.MAGENTA}[*] Launching {'1 bot' if count == 1 else f'{count} bots'} to PIN {pin}...")
    
    tasks = []
    for i in range(count):
        bot_name = name if count == 1 else f"{name}{i+1}"
        tasks.append(asyncio.create_task(create_bot(pin, bot_name, ans_data, ans_delay, auto_ans, correct_pct)))
        if count > 1:
            await asyncio.sleep(join_delay) 
    
    if tasks:
        await asyncio.gather(*tasks)

async def main():
    os.system('cls' if os.name == 'nt' else 'clear')
    print(Fore.MAGENTA + Style.BRIGHT + "    ---- KahootTool by Ghost0Dev ----\n")
    
    print(f"{Fore.WHITE}[1] {Fore.CYAN}Flooder Mode")
    print(f"{Fore.WHITE}[2] {Fore.CYAN}Alone Mode")
    
    choice = input(f"\n{Fore.YELLOW}Select Mode (1/2): {Fore.WHITE}").strip()
    
    pin = input(f"{Fore.WHITE}Game PIN: {Fore.CYAN}").strip().replace(" ", "")
    if not pin: return
    
    if choice == "2":
        name = input(f"{Fore.WHITE}Username: {Fore.CYAN}").strip() or "GhostBot"
        count = 1
    else:
        name = input(f"{Fore.WHITE}Bot Name: {Fore.CYAN}").strip() or "GhostBot"
        count = int(input(f"{Fore.WHITE}Bot Count: {Fore.CYAN}").strip() or 10)

    uuid = input(f"{Fore.WHITE}Quiz UUID (Optional): {Fore.CYAN}").strip()
    
    data = {
        'pin': pin,
        'name': name,
        'count': count,
        'quiz_id': uuid,
        'success_rate': 100,
        'delay_min': 0.2,
        'delay_max': 0.8,
        'join_delay': 0.05
    }
    
    try:
        await start_tool(data)
    except KeyboardInterrupt:
        print(Fore.YELLOW + "\n[*] Stopped.")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass

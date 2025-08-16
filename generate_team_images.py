import os
import requests
from PIL import Image, ImageDraw, ImageFont

# --- CONFIGURATION ---
FPL_MANAGER_ID = "6638986" # 🚨 CHANGE THIS to your FPL manager ID
FPL_LEAGUE_ID = "70625"    # 🚨 CHANGE THIS to your classic league ID

# --- FILE PATHS ---
BACKGROUND_IMAGE_PATH = "pitch-graphic-t77-OTdp.png"
FONT_PATH = "font.ttf"
HEADSHOTS_DIR = "player_headshots"
JERSEYS_DIR = "team_jerseys"
OUTPUT_HEADSHOT_IMAGE = "team_headshots.png"
OUTPUT_JERSEY_IMAGE = "team_jerseys.png"

# --- API & DATA ---
BASE_API_URL = "https://fantasy.premierleague.com/api/"
REQUEST_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36'
}

# --- LAYOUT & STYLING ---
PITCH_X_START = 200
PITCH_X_END = 1216
GK_Y_COORDINATE = 65
DEF_Y_COORDINATE = 265
MID_Y_COORDINATE = 465
FWD_Y_COORDINATE = 665
BENCH_X_COORDINATE = 80
BENCH_Y_START = 65
BENCH_Y_SPACING = 180
SUMMARY_X_COORDINATE = 1300
SUMMARY_Y_START = 40
SUMMARY_LINE_SPACING = 35

# Font sizes
NAME_FONT_SIZE = 22
POINTS_FONT_SIZE = 20
CAPTAIN_FONT_SIZE = 22
SUMMARY_FONT_SIZE = 24

# Fetches the manager's full history for accurate point totals
def get_fpl_data(current_gameweek):
    """Fetches all necessary data from the FPL APIs."""
    print(f"Fetching FPL data for Gameweek {current_gameweek}...")
    try:
        bootstrap_data = requests.get(f"{BASE_API_URL}bootstrap-static/", headers=REQUEST_HEADERS).json()
        picks_data = requests.get(f"{BASE_API_URL}entry/{FPL_MANAGER_ID}/event/{current_gameweek}/picks/", headers=REQUEST_HEADERS).json()
        live_data = requests.get(f"{BASE_API_URL}event/{current_gameweek}/live/", headers=REQUEST_HEADERS).json()
        league_data = requests.get(f"{BASE_API_URL}leagues-classic/{FPL_LEAGUE_ID}/standings/", headers=REQUEST_HEADERS).json()
        # Fetch manager's full history to get score from last week
        manager_history = requests.get(f"{BASE_API_URL}entry/{FPL_MANAGER_ID}/history/", headers=REQUEST_HEADERS).json()
        
        print("✅ FPL data fetched successfully.")
        return {
            "all_players": {p['id']: p for p in bootstrap_data['elements']},
            "all_teams": {t['id']: t for t in bootstrap_data['teams']},
            "user_picks": picks_data['picks'],
            "entry_history": picks_data['entry_history'],
            "live_points": {p['id']: p['stats']['total_points'] for p in live_data['elements']},
            "league_data": league_data,
            "manager_history": manager_history
        }
    except requests.exceptions.RequestException as e:
        print(f"❌ Error fetching FPL data: {e}. Check your IDs.")
        return None

def calculate_player_coordinates(fpl_data):
    """Calculates dynamic (x, y) coordinates for each player based on formation."""
    starters = [p for p in fpl_data['user_picks'] if p['position'] <= 11]
    bench = [p for p in fpl_data['user_picks'] if p['position'] > 11]
    
    player_info = fpl_data['all_players']
    
    positions = {1: [], 2: [], 3: [], 4: []}
    for player_pick in starters:
        player_type = player_info[player_pick['element']]['element_type']
        positions[player_type].append(player_pick)

    coordinates = {}
    pitch_width = PITCH_X_END - PITCH_X_START
    
    if positions[1]:
        coordinates[positions[1][0]['element']] = ((PITCH_X_START + PITCH_X_END) // 2, GK_Y_COORDINATE)
    
    for pos_type, y_coord in [(2, DEF_Y_COORDINATE), (3, MID_Y_COORDINATE), (4, FWD_Y_COORDINATE)]:
        num_players = len(positions[pos_type])
        for i, player_pick in enumerate(positions[pos_type]):
            x = PITCH_X_START + ((i + 1) * pitch_width) / (num_players + 1)
            coordinates[player_pick['element']] = (int(x), y_coord)
    
    for i, player_pick in enumerate(bench):
        x, y = BENCH_X_COORDINATE, BENCH_Y_START + (i * BENCH_Y_SPACING)
        coordinates[player_pick['element']] = (x, y)
        
    return coordinates

def generate_image(image_type, fpl_data, coordinates, summary_data):
    """Generates a team image using either headshots or jerseys."""
    print(f"Generating {image_type} image...")

    try:
        background = Image.open(BACKGROUND_IMAGE_PATH).convert("RGBA")
        draw = ImageDraw.Draw(background)
        name_font = ImageFont.truetype(FONT_PATH, NAME_FONT_SIZE)
        points_font = ImageFont.truetype(FONT_PATH, POINTS_FONT_SIZE)
        captain_font = ImageFont.truetype(FONT_PATH, CAPTAIN_FONT_SIZE)
        summary_font = ImageFont.truetype(FONT_PATH, SUMMARY_FONT_SIZE)
    except Exception as e:
        print(f"❌ Error loading resources: {e}. Make sure background and font files are correct.")
        return

    # --- Draw Players ---
    for player_pick in fpl_data['user_picks']:
        player_id = player_pick['element']
        player_info = fpl_data['all_players'][player_id]
        
        player_name = player_info['web_name']
        player_points = fpl_data['live_points'].get(player_id, 0) * player_pick.get('multiplier', 1)
        
        asset_img = None
        asset_size = (88, 112)
        
        if image_type == "headshot":
            headshot_path = os.path.join(HEADSHOTS_DIR, f"{player_name}_{player_id}.png")
            try:
                asset_img = Image.open(headshot_path).convert("RGBA")
            except FileNotFoundError:
                team_id = player_info['team']
                team_name = fpl_data['all_teams'][team_id]['name'].replace(' ', '_')
                kit = 'goalkeeper' if player_info['element_type'] == 1 else 'home'
                jersey_path = os.path.join(JERSEYS_DIR, f"{team_name}_{kit}.webp")
                try:
                    asset_img = Image.open(jersey_path).convert("RGBA")
                    asset_size = (110, 110)
                except FileNotFoundError: continue
        else: # Jersey
            team_id = player_info['team']
            team_name = fpl_data['all_teams'][team_id]['name'].replace(' ', '_')
            kit = 'goalkeeper' if player_info['element_type'] == 1 else 'home'
            jersey_path = os.path.join(JERSEYS_DIR, f"{team_name}_{kit}.webp")
            asset_size = (110, 110)
            try:
                asset_img = Image.open(jersey_path).convert("RGBA")
            except FileNotFoundError: continue
        
        asset_img = asset_img.resize(asset_size, Image.LANCZOS)
        x, y = coordinates[player_id]
        paste_x, paste_y = x - asset_img.width // 2, y - asset_img.height // 2
        background.paste(asset_img, (paste_x, paste_y), asset_img)

        name_text, points_text = player_name, f"{player_points} pts"
        name_bbox, points_bbox = draw.textbbox((0,0), name_text, font=name_font), draw.textbbox((0,0), points_text, font=points_font)
        box_width, box_height = max(name_bbox[2], points_bbox[2]) + 10, (name_bbox[3] - name_bbox[1]) + (points_bbox[3] - points_bbox[1]) - 5
        box_x, box_y = x - box_width // 2, y + 55
        draw.rounded_rectangle([box_x, box_y, box_x + box_width, box_y + box_height], radius=5, fill=(0,0,0,100))
        points_text_height = points_bbox[3] - points_bbox[1]
        points_box_y, points_box_height = (box_y + 35) - 5, points_text_height + 10
        draw.rounded_rectangle([box_x, points_box_y, box_x + box_width, points_box_y + points_box_height], radius=5, fill=(0, 135, 81, 150))
        draw.text((x - name_bbox[2]/2, box_y), name_text, font=name_font, fill="white")
        draw.text((x - points_bbox[2]/2, box_y + 30), points_text, font=points_font, fill="white")

        if player_pick['is_captain']:
            draw.text((paste_x + 80, paste_y - 5), "C", font=captain_font, fill="black", stroke_width=2, stroke_fill="yellow")
        elif player_pick['is_vice_captain']:
            draw.text((paste_x + 80, paste_y - 5), "V", font=captain_font, fill="black", stroke_width=2, stroke_fill="white")

    # --- Draw Summary Text in Top Right ---
    summary_strings = [
        f"League Rank: {summary_data['rank']}",
        f"GW Points: {summary_data['gw_points']}",
        f"Total Points: {summary_data['total_points']}"
    ]
    
    for i, text in enumerate(summary_strings):
        y_pos = SUMMARY_Y_START + (i * SUMMARY_LINE_SPACING)
        text_bbox = draw.textbbox((0, 0), text, font=summary_font)
        text_width = text_bbox[2] - text_bbox[0]
        x_pos = SUMMARY_X_COORDINATE - text_width
        draw.text((x_pos, y_pos), text, font=summary_font, fill="white", stroke_width=1, stroke_fill="black")

    # --- Save Final Image ---
    output_filename = OUTPUT_HEADSHOT_IMAGE if image_type == "headshot" else OUTPUT_JERSEY_IMAGE
    background.save(output_filename)
    print(f"✅ Successfully saved {output_filename}")


if __name__ == "__main__":
    # Automatically detect the current gameweek
    print("Finding current gameweek...")
    try:
        bootstrap_data = requests.get(f"{BASE_API_URL}bootstrap-static/", headers=REQUEST_HEADERS).json()
        current_gw_event = next((event for event in bootstrap_data['events'] if event['is_current']), None)
        
        if not current_gw_event:
            raise ValueError("No current gameweek found. The season may not have started.")
        
        current_gameweek = current_gw_event['id']
        print(f"✅ Current Gameweek is: {current_gameweek}")
    except (requests.exceptions.RequestException, ValueError) as e:
        print(f"❌ Error finding current gameweek: {e}")
        exit()

    fpl_data = get_fpl_data(current_gameweek)
    if fpl_data:
        coordinates = calculate_player_coordinates(fpl_data)

        # Manually calculate live points
        try:
            # 1. Calculate live GW points from the starting XI
            live_gw_points = 0
            starters = [p for p in fpl_data['user_picks'] if p['position'] <= 11]
            for player in starters:
                live_gw_points += fpl_data['live_points'].get(player['element'], 0) * player['multiplier']

            # 2. Subtract any transfer costs
            transfer_cost = fpl_data['entry_history']['event_transfers_cost']
            final_gw_points = live_gw_points - transfer_cost
            
            # 3. Get total points from *before* this gameweek and add the live score
            pre_gw_total = 0
            if current_gameweek > 1:
                # Find the previous gameweek in the manager's history
                prev_gw_history = next((gw for gw in fpl_data['manager_history']['current'] if gw['event'] == current_gameweek - 1), None)
                if prev_gw_history:
                    pre_gw_total = prev_gw_history['total_points']
            
            live_total_points = pre_gw_total + final_gw_points

            # 4. Find user's rank in their league (this is pre-live rank)
            manager_id_int = int(FPL_MANAGER_ID)
            standings = fpl_data['league_data']['standings']['results']
            user_entry = next((item for item in standings if item['entry'] == manager_id_int), None)
            rank = user_entry['rank'] if user_entry else 'N/A'
            
            summary_data = {
                "rank": rank,
                "gw_points": final_gw_points,
                "total_points": live_total_points
            }
        except (KeyError, TypeError) as e:
            print(f"❌ Could not process summary data. Error: {e}. Using default values.")
            summary_data = {"rank": "N/A", "gw_points": "N/A", "total_points": "N/A"}

        generate_image("headshot", fpl_data, coordinates, summary_data)
        generate_image("jersey", fpl_data, coordinates, summary_data)
        print("\nAll images generated!")
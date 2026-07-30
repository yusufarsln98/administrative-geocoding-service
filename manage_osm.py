#!/usr/bin/env python3
import os
import sys
import shutil
import subprocess
from pathlib import Path
import httpx

# Resolve paths relative to the script directory
PROJECT_DIR = Path(__file__).parent.resolve()
OSM_DIR = PROJECT_DIR / 'osm'
RAW_DIR = OSM_DIR / 'raw'
DATA_DIR = PROJECT_DIR / 'data'

# Ensure directories exist and have open permissions
os.makedirs(RAW_DIR, exist_ok=True)
try:
    os.chmod(OSM_DIR, 0o777)
    os.chmod(RAW_DIR, 0o777)
except Exception:
    pass

GEOFABRIK_INDEX_URL = 'https://download.geofabrik.de/index-v1-nogeom.json'


def fetch_geofabrik_index():
    print('Fetching Geofabrik region index...')
    try:
        response = httpx.get(GEOFABRIK_INDEX_URL, timeout=30.0)
        response.raise_for_status()
        geojson = response.json()
        
        entries = []
        for feature in geojson.get('features', []):
            properties = feature.get('properties', {})
            urls = properties.get('urls', {})
            pbf_url = urls.get('pbf')
            if pbf_url:
                entries.append({
                    'id': properties.get('id'),
                    'name': properties.get('name'),
                    'parent': properties.get('parent'),
                    'url': pbf_url,
                    'size': urls.get('pbf-size', 'unknown')
                })
        return entries
    except Exception as e:
        print(f'Error fetching Geofabrik index: {e}')
        sys.exit(1)


def run_search_flow(entries):
    while True:
        query = input('\nEnter search query (country/region name or exit search): ').strip().lower()
        if not query or query == 'exit':
            return []

        results = [e for e in entries if query in e['name'].lower() or query in e['id'].lower()]
        
        if not results:
            print('No matching regions found. Try again.')
            continue

        print('\nFound matching regions:')
        for idx, r in enumerate(results, 1):
            print(f"  [{idx}] {r['name']} ({r['id']}) - Size: {r['size']}")

        selection = input('\nSelect region numbers to download (comma separated, e.g., 1,3,4) or "c" to cancel: ').strip()
        if selection.lower() == 'c':
            continue

        selected_entries = []
        try:
            indices = [int(i.strip()) - 1 for i in selection.split(',') if i.strip()]
            for idx in indices:
                if 0 <= idx < len(results):
                    selected_entries.append(results[idx])
                else:
                    print(f'Warning: index {idx + 1} is out of bounds and was skipped.')
        except ValueError:
            print('Invalid input format. Please enter numbers separated by commas.')
            continue

        if selected_entries:
            return selected_entries


def browse_region(entries, parent_id=None):
    sub_entries = [e for e in entries if e['parent'] == parent_id]
    sub_entries.sort(key=lambda x: x['name'])
    
    if not sub_entries:
        print('No sub-regions found.')
        return []

    while True:
        parent_name = 'Continents/Global'
        if parent_id is not None:
            parent_entry = next((e for e in entries if e['id'] == parent_id), None)
            if parent_entry:
                parent_name = parent_entry['name']
            else:
                parent_name = parent_id

        print(f'\n--- Browse: {parent_name} ---')
        for idx, entry in enumerate(sub_entries, 1):
            has_sub = any(e['parent'] == entry['id'] for e in entries)
            suffix = ' >' if has_sub else ''
            print(f"  [{idx}] {entry['name']}{suffix} (Size: {entry['size']})")
        
        print('\nOptions:')
        print('  [s] Search for a region directly')
        print('  [b] Go back / cancel')
        
        choice = input('\nSelect a region (number/s/b): ').strip().lower()
        if choice == 'b':
            return []
        elif choice == 's':
            selected = run_search_flow(entries)
            if selected:
                return selected
            continue
        
        try:
            parts = [p.strip() for p in choice.split(',')]
            selected_entries = []
            for p in parts:
                if not p:
                    continue
                num = int(p) - 1
                if 0 <= num < len(sub_entries):
                    selected_entries.append(sub_entries[num])
                else:
                    print(f'Warning: option {num + 1} is out of bounds.')
            
            if not selected_entries:
                continue
                
            if len(selected_entries) == 1:
                entry = selected_entries[0]
                has_sub = any(e['parent'] == entry['id'] for e in entries)
                if has_sub:
                    print(f'\n--- {entry["name"]} ---')
                    print('  [1] Download this entire region')
                    print('  [2] Browse sub-regions inside this region')
                    sub_choice = input('\nSelect action (1-2) or "c" to cancel: ').strip()
                    if sub_choice == '2':
                        res = browse_region(entries, entry['id'])
                        if res:
                            return res
                        continue
                    elif sub_choice == '1':
                        return [entry]
                    else:
                        continue
            
            return selected_entries

        except ValueError:
            print('Invalid input.')


def download_pbf(entry):
    safe_filename = entry['id'].replace('/', '_') + '.osm.pbf'
    target_path = RAW_DIR / safe_filename
    
    print(f"\nDownloading {entry['name']}...")
    print(f"URL: {entry['url']}")
    print(f"Saving to: {target_path}")

    try:
        with httpx.stream('GET', entry['url'], follow_redirects=True) as response:
            response.raise_for_status()
            total_size = int(response.headers.get('content-length', 0))
            
            with open(target_path, 'wb') as f:
                downloaded = 0
                last_percent = -1
                for chunk in response.iter_bytes(chunk_size=1024 * 1024):
                    f.write(chunk)
                    downloaded += len(chunk)
                    if total_size > 0:
                        percent = int((downloaded / total_size) * 100)
                        if percent != last_percent and percent % 5 == 0:
                            print(f'Progress: {percent}% ({downloaded // (1024*1024)}MB / {total_size // (1024*1024)}MB)', end='\r')
                            last_percent = percent
                    else:
                        print(f'Downloaded: {downloaded // (1024*1024)}MB', end='\r')
        
        # Ensure world readable permissions
        os.chmod(target_path, 0o666)
        print('\nDownload complete!')
    except Exception as e:
        print(f'\nError downloading {entry["name"]}: {e}')
        if target_path.exists():
            target_path.unlink()


def get_downloaded_files():
    if not RAW_DIR.exists():
        return []
    return sorted(list(RAW_DIR.glob('*.osm.pbf')))


def list_downloaded_countries():
    files = get_downloaded_files()
    if not files:
        print('\nNo downloaded country datasets found.')
        return

    print('\nDownloaded datasets:')
    for idx, f in enumerate(files, 1):
        size_mb = f.stat().st_size // (1024 * 1024)
        print(f'  [{idx}] {f.name} ({size_mb} MB)')


def delete_downloaded_country():
    files = get_downloaded_files()
    if not files:
        print('\nNo downloaded country datasets found to delete.')
        return

    list_downloaded_countries()
    selection = input('\nSelect dataset number to delete (or "c" to cancel): ').strip()
    if selection.lower() == 'c':
        return

    try:
        idx = int(selection) - 1
        if 0 <= idx < len(files):
            file_to_delete = files[idx]
            file_to_delete.unlink()
            print(f'Deleted {file_to_delete.name}')
        else:
            print('Invalid selection.')
    except ValueError:
        print('Invalid input.')


def rebuild_and_import_database():
    raw_files = get_downloaded_files()
    if not raw_files:
        print('\n[Error] No downloaded countries found in osm/raw/. Download at least one country first.')
        return

    print('\n=========================================')
    print('Starting Database Rebuild and Import')
    print('=========================================')

    target_data_pbf = OSM_DIR / 'data.osm.pbf'

    # Step 1: Merge or copy PBF files
    if target_data_pbf.exists():
        try:
            target_data_pbf.unlink()
        except Exception:
            pass

    if len(raw_files) == 1:
        single_file = raw_files[0]
        print(f"Only 1 dataset found ({single_file.name}). Copying directly to 'data.osm.pbf'...")
        shutil.copy2(single_file, target_data_pbf)
        try:
            os.chmod(target_data_pbf, 0o666)
        except Exception:
            pass
    else:
        print(f'Found {len(raw_files)} datasets. Merging them using osmium-tool container...')
        # Build docker command
        cmd = [
            'docker', 'run', '--rm',
            '-v', f'{OSM_DIR}:/data',
            '-w', '/data',
            'danieljh/osmium', 'merge'
        ]
        for f in raw_files:
            cmd.append(f'raw/{f.name}')
        cmd.extend(['--overwrite', '-o', 'data.osm.pbf'])

        print(f"Running command: {' '.join(cmd)}")
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            print('\n[Error] Failed to merge OSM PBF files!')
            print(f'Stderr: {result.stderr}')
            return
        try:
            os.chmod(target_data_pbf, 0o666)
        except Exception:
            pass
        print('Datasets merged successfully!')

    # Step 2: Stop and tear down old Nominatim container/network
    print('\nTearing down old Nominatim container...')
    subprocess.run(['docker', 'compose', 'down', '-v'], cwd=PROJECT_DIR)

    # Step 3: Clean up data/ folder as root
    print('\nPurging previous database directory...')
    clean_cmd = ['docker', 'run', '--rm', '-v', f'{PROJECT_DIR}:/workspace', '-w', '/workspace', 'alpine', 'rm', '-rf', 'data']
    subprocess.run(clean_cmd, cwd=PROJECT_DIR)

    # Step 4: Pre-create postgres 16 structure and set write permissions
    print('\nPre-creating postgres data structure...')
    os.makedirs(DATA_DIR / '16' / 'main', exist_ok=True)
    try:
        os.chmod(DATA_DIR, 0o777)
    except Exception:
        pass

    # Step 5: Start container to run import
    print('\nStarting Nominatim container to begin fresh import...')
    result = subprocess.run(['docker', 'compose', 'up', '-d'], cwd=PROJECT_DIR, capture_output=True, text=True)
    if result.returncode != 0:
        print('[Error] Failed to start Nominatim docker container.')
        print(result.stderr)
        return

    print('\n=========================================')
    print('Import started successfully!')
    print('=========================================')
    print('You can monitor the import logs by running:')
    print('  docker compose logs -f')
    print('=========================================')


def update_all_datasets(entries):
    files = get_downloaded_files()
    if not files:
        print('\nNo downloaded country datasets found to update.')
        return

    print(f'\nFound {len(files)} datasets. Updating all to their latest versions...')
    
    # Pre-map Geofabrik entries by their safe filename
    entry_map = {}
    for entry in entries:
        safe_name = entry['id'].replace('/', '_') + '.osm.pbf'
        entry_map[safe_name] = entry

    for f in files:
        entry = entry_map.get(f.name)
        if entry:
            download_pbf(entry)
        else:
            print(f"Warning: Could not find update URL for local file '{f.name}'. Skipping.")


def main():
    # Cache region list
    entries = fetch_geofabrik_index()

    while True:
        print('\n=== OSM DOWNLOADER & NOMINATIM DB MANAGER ===')
        print('1. Search & download country/region datasets')
        print('2. List currently downloaded datasets')
        print('3. Delete a downloaded dataset')
        print('4. Rebuild database with all downloaded datasets')
        print('5. Update all downloaded datasets to latest')
        print('6. Exit')
        
        choice = input('\nEnter choice (1-6): ').strip()
        
        if choice == '1':
            selected = browse_region(entries)
            for entry in selected:
                download_pbf(entry)
        elif choice == '2':
            list_downloaded_countries()
        elif choice == '3':
            delete_downloaded_country()
        elif choice == '4':
            rebuild_and_import_database()
        elif choice == '5':
            update_all_datasets(entries)
        elif choice == '6':
            print('Goodbye!')
            break
        else:
            print('Invalid option. Please choose a number between 1 and 6.')


if __name__ == '__main__':
    main()

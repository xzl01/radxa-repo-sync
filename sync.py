import os
import sys
import tarfile
import shutil
import argparse
import time
import logging
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
import requests
import subprocess
from functools import wraps

# Global logger instance
logger = None


def setup_logging(log_dir='/var/log/github-artifacts', log_level=logging.INFO):
    """
    Setup logging with both file and console handlers.

    Args:
        log_dir: Directory to store log files
        log_level: Logging level (default: INFO)

    Returns:
        logging.Logger: Configured logger instance
    """
    global logger

    # Create logger
    logger = logging.getLogger('github_artifacts')
    logger.setLevel(log_level)

    # Clear existing handlers
    logger.handlers.clear()

    # Create log directory if it doesn't exist
    log_path = Path(log_dir)
    try:
        log_path.mkdir(parents=True, exist_ok=True)
    except PermissionError:
        # Fallback to user's home directory if /var/log is not writable
        log_path = Path.home() / '.github-artifacts' / 'logs'
        log_path.mkdir(parents=True, exist_ok=True)
        print(f"Warning: Cannot write to {log_dir}, using {log_path} instead")

    # Create log filename with timestamp
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    log_file = log_path / f'download_{timestamp}.log'

    # File handler - detailed logs
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    file_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    file_handler.setFormatter(file_formatter)

    # Console handler - important logs only
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_formatter = logging.Formatter('%(message)s')
    console_handler.setFormatter(console_formatter)

    # Add handlers
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    logger.info(f"Logging initialized. Log file: {log_file}")
    logger.info(f"Log level: {logging.getLevelName(log_level)}")

    return logger


def retry_on_error(max_retries=3, initial_delay=1, backoff_factor=2, exceptions=(Exception,)):
    """
    Decorator for retrying functions with exponential backoff.

    Args:
        max_retries: Maximum number of retry attempts
        initial_delay: Initial delay in seconds before first retry
        backoff_factor: Multiplier for delay between retries
        exceptions: Tuple of exceptions to catch and retry

    Returns:
        Decorated function with retry logic
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            delay = initial_delay
            last_exception = None

            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < max_retries:
                        msg = f"  ⚠ Attempt {attempt + 1}/{max_retries + 1} failed: {e}"
                        if logger:
                            logger.warning(msg)
                        else:
                            print(msg)
                        retry_msg = f"  ⏳ Retrying in {delay} seconds..."
                        if logger:
                            logger.info(retry_msg)
                        else:
                            print(retry_msg)
                        time.sleep(delay)
                        delay *= backoff_factor
                    else:
                        fail_msg = f"  ✗ All {max_retries + 1} attempts failed"
                        if logger:
                            logger.error(fail_msg)
                        else:
                            print(fail_msg)
                        raise last_exception

            # Should not reach here, but just in case
            if last_exception:
                raise last_exception

        return wrapper
    return decorator


def parse_repo_url(url):
    """
    Parse GitHub repository URL and extract owner/repo name.

    Args:
        url: GitHub repository URL (e.g., https://github.com/owner/repo)

    Returns:
        tuple: (owner, repo_name) or (None, None) if invalid
    """
    url = url.strip()
    if not url:
        return None, None

    # Remove trailing slashes and .git suffix
    url = url.rstrip('/')
    if url.endswith('.git'):
        url = url[:-4]

    # Parse URL
    parsed = urlparse(url)
    path_parts = parsed.path.strip('/').split('/')

    if len(path_parts) >= 2:
        owner = path_parts[0]
        repo = path_parts[1]
        if logger:
            logger.debug(f"Parsed URL {url} -> {owner}/{repo}")
        return owner, repo

    if logger:
        logger.warning(f"Failed to parse URL: {url}")
    return None, None


def check_aria2c_available():
    """
    Check if aria2c is available in the system.

    Returns:
        bool: True if aria2c is available, False otherwise
    """
    try:
        result = subprocess.run(
            ['aria2c', '--version'],
            capture_output=True,
            text=True
        )
        return result.returncode == 0
    except FileNotFoundError:
        return False


def download_with_aria2c(url, output_path, max_retries=3, connections=16):
    """
    Download file using aria2c for accelerated downloads.

    Args:
        url: URL to download from
        output_path: Path to save the downloaded file
        max_retries: Maximum number of retry attempts
        connections: Number of connections for parallel download

    Returns:
        bool: True if successful, False otherwise
    """
    output_path = Path(output_path)
    output_dir = output_path.parent
    output_name = output_path.name

    cmd = [
        'aria2c',
        '-x', str(connections),      # Max connections per server
        '-s', str(connections),      # Split file into N parts
        '-k', '1M',                  # Min split size
        '-m', str(max_retries),      # Max retries
        '--retry-wait', '3',         # Wait between retries
        '-d', str(output_dir),       # Output directory
        '-o', output_name,           # Output filename
        '--file-allocation=none',   # Faster for small files
        url
    ]

    msg = f"Downloading with aria2c ({connections} connections): {url}"
    if logger:
        logger.info(msg)
    else:
        print(msg)

    try:
        # Run aria2c with real-time output for progress display
        result = subprocess.run(cmd)

        if result.returncode == 0 and output_path.exists():
            success_msg = f"✓ Downloaded successfully to {output_path}"
            if logger:
                logger.info(success_msg)
            else:
                print(success_msg)
            return True
        else:
            error_msg = f"✗ aria2c failed with exit code {result.returncode}"
            if logger:
                logger.error(error_msg)
            else:
                print(error_msg)
            # Clean up partial download
            if output_path.exists():
                output_path.unlink()
            return False

    except Exception as e:
        error_msg = f"✗ aria2c error: {e}"
        if logger:
            logger.error(error_msg)
        else:
            print(error_msg)
        if output_path.exists():
            output_path.unlink()
        return False


def download_with_requests(url, output_path, max_retries=3):
    """
    Download file using requests library.

    Args:
        url: URL to download from
        output_path: Path to save the downloaded file
        max_retries: Maximum number of retry attempts

    Returns:
        bool: True if successful, False otherwise
    """
    msg = f"Downloading from: {url}"
    if logger:
        logger.info(msg)
    else:
        print(msg)

    delay = 1
    for attempt in range(max_retries + 1):
        try:
            response = requests.get(url, stream=True, timeout=30)
            response.raise_for_status()

            # Download with progress indication
            total_size = int(response.headers.get('content-length', 0))

            with open(output_path, 'wb') as f:
                if total_size == 0:
                    f.write(response.content)
                else:
                    downloaded = 0
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                            downloaded += len(chunk)
                            # Simple progress indicator
                            percent = (downloaded / total_size) * 100
                            print(f"\rProgress: {percent:.1f}%", end='', flush=True)
                    print()  # New line after progress

            success_msg = f"✓ Downloaded successfully to {output_path}"
            if logger:
                logger.info(success_msg)
            else:
                print(success_msg)
            return True

        except requests.exceptions.RequestException as e:
            if attempt < max_retries:
                warn_msg = f"\n  ⚠ Attempt {attempt + 1}/{max_retries + 1} failed: {e}"
                retry_msg = f"  ⏳ Retrying in {delay} seconds..."
                if logger:
                    logger.warning(warn_msg)
                    logger.info(retry_msg)
                else:
                    print(warn_msg)
                    print(retry_msg)
                time.sleep(delay)
                delay *= 2  # Exponential backoff
                # Clean up partial download
                if os.path.exists(output_path):
                    os.remove(output_path)
            else:
                error_msg = f"\n✗ Failed to download after {max_retries + 1} attempts: {e}"
                if logger:
                    logger.error(error_msg)
                else:
                    print(error_msg)
                # Clean up partial download
                if os.path.exists(output_path):
                    os.remove(output_path)
                return False

    return False


def download_artifact(owner, repo, output_path, max_retries=3, use_aria2c=False, aria2c_connections=16):
    """
    Download artifact.tar from GitHub releases/tag/github-pages with retry logic.

    Args:
        owner: GitHub repository owner
        repo: Repository name
        output_path: Path to save the downloaded file
        max_retries: Maximum number of retry attempts
        use_aria2c: Whether to use aria2c for accelerated download
        aria2c_connections: Number of connections for aria2c

    Returns:
        bool: True if successful, False otherwise
    """
    # Construct the artifact URL
    artifact_url = f"https://github.com/{owner}/{repo}/releases/download/github-pages/artifact.tar"

    if use_aria2c:
        return download_with_aria2c(artifact_url, output_path, max_retries, aria2c_connections)
    else:
        return download_with_requests(artifact_url, output_path, max_retries)


def extract_tar(tar_path, extract_to, max_retries=2):
    """
    Extract tar file to specified directory with retry logic.

    Args:
        tar_path: Path to tar file
        extract_to: Directory to extract to
        max_retries: Maximum number of retry attempts

    Returns:
        bool: True if successful, False otherwise
    """
    delay = 1
    for attempt in range(max_retries + 1):
        try:
            extract_msg = f"Extracting {tar_path} to {extract_to}"
            if logger:
                logger.info(extract_msg)
            else:
                print(extract_msg)

            with tarfile.open(tar_path, 'r') as tar:
                tar.extractall(path=extract_to)

            success_msg = "✓ Extracted successfully"
            if logger:
                logger.info(success_msg)
            else:
                print(success_msg)
            return True

        except Exception as e:
            if attempt < max_retries:
                warn_msg = f"  ⚠ Attempt {attempt + 1}/{max_retries + 1} failed: {e}"
                retry_msg = f"  ⏳ Retrying in {delay} seconds..."
                if logger:
                    logger.warning(warn_msg)
                    logger.info(retry_msg)
                else:
                    print(warn_msg)
                    print(retry_msg)
                time.sleep(delay)
                delay *= 2
                # Clean up partial extraction
                if os.path.exists(extract_to):
                    shutil.rmtree(extract_to)
                    os.makedirs(extract_to, exist_ok=True)
            else:
                error_msg = f"✗ Failed to extract after {max_retries + 1} attempts: {e}"
                if logger:
                    logger.error(error_msg)
                else:
                    print(error_msg)
                return False

    return False


def move_to_mirror(source_dir, repo_name, mirror_dir, max_retries=2):
    """
    Move extracted directory to /mirror with repo name, removing existing if present.

    Args:
        source_dir: Source directory to move
        repo_name: Repository name (used as target directory name)
        mirror_dir: Mirror base directory
        max_retries: Maximum number of retry attempts

    Returns:
        bool: True if successful, False otherwise
    """
    target_path = Path(mirror_dir) / repo_name

    delay = 1
    for attempt in range(max_retries + 1):
        try:
            # Remove existing directory if present
            if target_path.exists():
                remove_msg = f"Removing existing directory: {target_path}"
                if logger:
                    logger.info(remove_msg)
                else:
                    print(remove_msg)
                shutil.rmtree(target_path)

            # Ensure mirror directory exists
            Path(mirror_dir).mkdir(parents=True, exist_ok=True)

            # Move the directory
            move_msg = f"Moving {source_dir} to {target_path}"
            if logger:
                logger.info(move_msg)
            else:
                print(move_msg)
            shutil.move(str(source_dir), str(target_path))

            success_msg = f"✓ Moved to {target_path}"
            if logger:
                logger.info(success_msg)
            else:
                print(success_msg)
            return True

        except Exception as e:
            if attempt < max_retries:
                warn_msg = f"  ⚠ Attempt {attempt + 1}/{max_retries + 1} failed: {e}"
                retry_msg = f"  ⏳ Retrying in {delay} seconds..."
                if logger:
                    logger.warning(warn_msg)
                    logger.info(retry_msg)
                else:
                    print(warn_msg)
                    print(retry_msg)
                time.sleep(delay)
                delay *= 2
            else:
                error_msg = f"✗ Failed to move directory after {max_retries + 1} attempts: {e}"
                if logger:
                    logger.error(error_msg)
                else:
                    print(error_msg)
                return False

    return False


def process_repository(repo_url, tmp_dir, mirror_dir, max_retries=3, use_aria2c=False, aria2c_connections=16):
    """
    Process a single repository: download, extract, and move.

    Args:
        repo_url: GitHub repository URL
        tmp_dir: Temporary directory for downloads
        mirror_dir: Mirror directory for final placement
        max_retries: Maximum number of retry attempts for operations

    Returns:
        bool: True if successful, False otherwise
    """
    separator = f"\n{'='*60}"
    process_msg = f"Processing: {repo_url}"
    if logger:
        logger.info(separator)
        logger.info(process_msg)
        logger.info('='*60)
    else:
        print(separator)
        print(process_msg)
        print('='*60)

    # Parse repository URL
    owner, repo = parse_repo_url(repo_url)
    if not owner or not repo:
        error_msg = f"✗ Invalid repository URL: {repo_url}"
        if logger:
            logger.error(error_msg)
        else:
            print(error_msg)
        return False

    repo_info = f"Repository: {owner}/{repo}"
    if logger:
        logger.info(repo_info)
    else:
        print(repo_info)

    # Prepare paths
    tar_filename = f"{repo}.tar"
    tar_path = Path(tmp_dir) / tar_filename
    extract_dir = Path(tmp_dir) / repo

    # Step 1: Download artifact
    if not download_artifact(owner, repo, tar_path, max_retries, use_aria2c, aria2c_connections):
        return False

    # Step 2: Extract tar file
    if extract_dir.exists():
        shutil.rmtree(extract_dir)
    extract_dir.mkdir(parents=True, exist_ok=True)

    if not extract_tar(tar_path, extract_dir, max_retries):
        # Cleanup
        if tar_path.exists():
            tar_path.unlink()
        return False

    # Step 3: Move to mirror directory
    if not move_to_mirror(extract_dir, repo, mirror_dir, max_retries):
        # Cleanup
        if tar_path.exists():
            tar_path.unlink()
        if extract_dir.exists():
            shutil.rmtree(extract_dir)
        return False

    # Cleanup tar file
    if tar_path.exists():
        tar_path.unlink()
        cleanup_msg = "✓ Cleaned up temporary tar file"
        if logger:
            logger.info(cleanup_msg)
        else:
            print(cleanup_msg)

    success_msg = f"✓ Successfully processed {repo}"
    if logger:
        logger.info(success_msg)
    else:
        print(success_msg)
    return True


def main():
    """Main function to orchestrate the download and processing."""
    parser = argparse.ArgumentParser(
        description='Download GitHub artifacts from releases/tag/github-pages'
    )
    parser.add_argument(
        'input_file',
        help='File containing GitHub repository URLs (one per line)'
    )
    parser.add_argument(
        '--tmp-dir',
        default='/tmp',
        help='Temporary directory for downloads (default: /tmp)'
    )
    parser.add_argument(
        '--mirror-dir',
        default='/mirror/radxa-deb/',
        help='Mirror directory for final placement (default: /mirror)'
    )
    parser.add_argument(
        '--max-retries',
        type=int,
        default=3,
        help='Maximum number of retry attempts for failed operations (default: 3)'
    )
    parser.add_argument(
        '--log-dir',
        default='/var/log/github-artifacts',
        help='Directory to store log files (default: /var/log/github-artifacts)'
    )
    parser.add_argument(
        '--log-level',
        default='INFO',
        choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'],
        help='Logging level (default: INFO)'
    )
    parser.add_argument(
        '--aria2c',
        action='store_true',
        help='Use aria2c for accelerated downloads (requires aria2c installed)'
    )
    parser.add_argument(
        '--aria2c-connections',
        type=int,
        default=16,
        help='Number of connections for aria2c (default: 16)'
    )

    args = parser.parse_args()

    # Setup logging
    log_level = getattr(logging, args.log_level.upper())
    setup_logging(args.log_dir, log_level)

    # Check if input file exists
    input_file = Path(args.input_file)
    if not input_file.exists():
        error_msg = f"Error: Input file not found: {args.input_file}"
        logger.error(error_msg)
        sys.exit(1)

    # Read repository URLs
    logger.info(f"Reading repository URLs from: {args.input_file}")
    with open(input_file, 'r') as f:
        repo_urls = [line.strip() for line in f if line.strip() and not line.strip().startswith('#')]

    if not repo_urls:
        logger.error("Error: No repository URLs found in input file")
        sys.exit(1)

    logger.info(f"Found {len(repo_urls)} repository URL(s)")

    # Ensure tmp directory exists
    Path(args.tmp_dir).mkdir(parents=True, exist_ok=True)
    logger.info(f"Using temporary directory: {args.tmp_dir}")
    logger.info(f"Using mirror directory: {args.mirror_dir}")
    logger.info(f"Max retries: {args.max_retries}")

    # Check aria2c availability if requested
    use_aria2c = args.aria2c
    if use_aria2c:
        if check_aria2c_available():
            logger.info(f"Using aria2c with {args.aria2c_connections} connections")
        else:
            logger.warning("aria2c not found, falling back to requests")
            use_aria2c = False

    # Process each repository
    success_count = 0
    failed_count = 0
    failed_repos = []

    for repo_url in repo_urls:
        if process_repository(repo_url, args.tmp_dir, args.mirror_dir, args.max_retries, use_aria2c, args.aria2c_connections):
            success_count += 1
        else:
            failed_count += 1
            failed_repos.append(repo_url)

    # Summary
    logger.info(f"\n{'='*60}")
    logger.info("SUMMARY")
    logger.info('='*60)
    logger.info(f"Total repositories: {len(repo_urls)}")
    logger.info(f"✓ Successful: {success_count}")
    logger.info(f"✗ Failed: {failed_count}")

    if failed_repos:
        logger.error("\nFailed repositories:")
        for repo in failed_repos:
            logger.error(f"  - {repo}")

    logger.info("\nScript execution completed.")

    if failed_count > 0:
        sys.exit(1)


if __name__ == '__main__':
    main()

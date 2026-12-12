"""Las --opciones largas de las órdenes que lee el cortafuegos (shell.opciones): todas, y las que llevan un
valor obligatorio, que puede ir en la palabra siguiente. Todas estas órdenes aceptan una abreviatura que solo
encaje con una opción (getopt_long, argp o parse-options): «cp --target-dir=X» es «--target-directory=X».

Lo escribe scripts/largas.py, desde la ayuda de cada orden; rsync, zip y awk, a mano. No se edita a mano.
Hecho con: cp (GNU coreutils) 9.7, tar (GNU tar) 1.35, sed (GNU sed) 4.9, GNU Wget 1.25.0, cpio (GNU cpio) 2.15,
gzip 1.13, xz (XZ Utils) 5.8.1, fallocate from util-linux 2.41.5, git version 2.47.3.
"""

from typing import Dict, FrozenSet, Tuple

_LARGAS = {
    'awk': (
        'assign bignum characters-as-bytes copyright csv debug dump dump-variables exec field-separator file '
        'gen-pot help include interactive lint lint-old load no-optimize non-decimal-data optimize persist posix '
        'pretty-print profile random re-interval sandbox source sprintf trace traditional usage use-lc-numeric '
        'version',
        'assign exec field-separator file include load random source sprintf',
    ),
    'chgrp': (
        'changes dereference from help no-dereference no-preserve-root preserve-root quiet recursive reference '
        'silent verbose version',
        'from reference',
    ),
    'chmod': (
        'changes dereference help no-dereference no-preserve-root preserve-root quiet recursive reference silent '
        'verbose version',
        'reference',
    ),
    'chown': (
        'changes dereference from help no-dereference no-preserve-root preserve-root quiet recursive reference '
        'silent verbose version',
        'from reference',
    ),
    'cp': (
        'archive attributes-only backup context copy-contents debug dereference force help interactive '
        'keep-directory-symlink link no-clobber no-dereference no-preserve no-target-directory one-file-system '
        'parents preserve recursive reflink remove-destination sparse strip-trailing-slashes suffix symbolic-link '
        'target-directory update verbose version',
        'no-preserve sparse suffix target-directory',
    ),
    'cpio': (
        'absolute-filenames append block-size create dereference device-independent directory dot extract file '
        'force-local format help ignore-devno ignore-dirnlink io-size link list make-directories message '
        'no-absolute-filenames no-preserve-owner nonmatching null numeric-uid-gid only-verify-crc owner '
        'pass-through pattern-file preserve-modification-time quiet rename renumber-inodes reproducible '
        'reset-access-time rsh-command sparse swap swap-bytes swap-halfwords to-stdout unconditional usage '
        'verbose version warning',
        'block-size directory file format io-size message owner pattern-file rsh-command warning',
    ),
    'csplit': (
        'digits elide-empty-files help keep-files prefix quiet silent suffix-format suppress-matched version',
        'digits prefix suffix-format',
    ),
    'fallocate': (
        'collapse-range dig-holes help insert-range keep-size length offset posix punch-hole verbose version '
        'zero-range',
        'length offset',
    ),
    'git archive': (
        'add-file add-virtual-file exec format list mtime no-add-file no-add-virtual-file no-exec no-format '
        'no-list no-output no-prefix no-remote no-verbose no-worktree-attributes output prefix remote verbose '
        'worktree-attributes',
        'add-file add-virtual-file exec format mtime output prefix remote',
    ),
    'git branch': (
        'abbrev all color column contains copy create-reflog delete edit-description force format ignore-case '
        'list merged move no-abbrev no-color no-column no-contains no-copy no-create-reflog no-delete '
        'no-edit-description no-force no-format no-ignore-case no-list no-merged no-move no-omit-empty '
        'no-points-at no-quiet no-recurse-submodules no-set-upstream-to no-show-current no-sort no-track '
        'no-unset-upstream no-verbose omit-empty points-at quiet recurse-submodules remotes set-upstream-to '
        'show-current sort track unset-upstream verbose',
        'contains format merged no-contains no-merged points-at set-upstream-to sort',
    ),
    'git bundle': (
        'no-progress no-quiet no-version progress quiet version',
        'version',
    ),
    'git clone': (
        'also-filter-submodules bare branch bundle-uri checkout config depth dissociate filter hardlinks ipv4 '
        'ipv6 jobs local mirror no-also-filter-submodules no-bare no-branch no-bundle-uri no-checkout no-config '
        'no-depth no-dissociate no-filter no-hardlinks no-jobs no-local no-mirror no-origin no-progress no-quiet '
        'no-recurse-submodules no-recursive no-ref-format no-reference no-reference-if-able no-reject-shallow '
        'no-remote-submodules no-separate-git-dir no-server-option no-shallow-exclude no-shallow-since '
        'no-shallow-submodules no-shared no-single-branch no-sparse no-tags no-template no-upload-pack no-verbose '
        'origin progress quiet recurse-submodules recursive ref-format reference reference-if-able reject-shallow '
        'remote-submodules separate-git-dir server-option shallow-exclude shallow-since shallow-submodules shared '
        'single-branch sparse tags template upload-pack verbose',
        'branch bundle-uri config depth filter jobs origin ref-format reference reference-if-able '
        'separate-git-dir server-option shallow-exclude shallow-since template upload-pack',
    ),
    'git config': (
        'add all append blob bool bool-or-int bool-or-str comment default edit expiry-date file fixed-value get '
        'get-all get-color get-colorbool get-regexp get-urlmatch global includes int list local name-only no-all '
        'no-append no-blob no-comment no-default no-file no-fixed-value no-global no-includes no-local '
        'no-name-only no-null no-regexp no-show-names no-show-origin no-show-scope no-system no-type no-url '
        'no-value no-worktree null path regexp remove-section rename-section replace-all show-names show-origin '
        'show-scope system type unset unset-all url value worktree',
        'blob comment default file type url value',
    ),
    'git format-patch': (
        'add-header attach base binary cc cover-from-description cover-letter creation-factor description-file '
        'filename-max-length force-in-body-from from ignore-if-in-upstream in-reply-to inline interdiff '
        'keep-subject no-add-header no-attach no-base no-binary no-cc no-cover-from-description no-cover-letter '
        'no-creation-factor no-description-file no-filename-max-length no-force-in-body-from no-from '
        'no-ignore-if-in-upstream no-in-reply-to no-interdiff no-numbered no-numbered-files no-progress no-quiet '
        'no-range-diff no-reroll-count no-rfc no-signature no-signature-file no-signoff no-start-number no-stat '
        'no-stdout no-suffix no-thread no-to no-zero-commit numbered numbered-files output-directory progress '
        'quiet range-diff reroll-count rfc signature signature-file signoff start-number stdout subject-prefix '
        'suffix thread to zero-commit',
        'add-header base cc cover-from-description creation-factor description-file filename-max-length '
        'in-reply-to interdiff output-directory range-diff reroll-count signature signature-file start-number '
        'subject-prefix suffix to',
    ),
    'git init': (
        'bare initial-branch no-bare no-initial-branch no-object-format no-quiet no-ref-format '
        'no-separate-git-dir no-template object-format quiet ref-format separate-git-dir shared template',
        'initial-branch object-format ref-format separate-git-dir template',
    ),
    'git notes': (
        'abort allow-empty commit dry-run file for-rewrite force ignore-missing message no-allow-empty no-dry-run '
        'no-for-rewrite no-force no-ignore-missing no-quiet no-ref no-separator no-stdin no-strategy '
        'no-stripspace no-verbose quiet reedit-message ref reuse-message separator stdin strategy stripspace '
        'verbose',
        'file for-rewrite message reedit-message ref reuse-message strategy',
    ),
    'git reflog': (
        'all dry-run expire expire-unreachable no-all no-dry-run no-rewrite no-single-worktree no-stale-fix '
        'no-updateref no-verbose rewrite single-worktree stale-fix updateref verbose',
        'expire expire-unreachable',
    ),
    'git remote': (
        'add all auto delete dry-run fetch master mirror no-add no-all no-auto no-delete no-dry-run no-fetch '
        'no-master no-mirror no-progress no-prune no-push no-tags no-track no-verbose progress prune push tags '
        'track verbose',
        'master track',
    ),
    'git stash': (
        'all include-untracked index keep-index message no-all no-include-untracked no-index no-keep-index '
        'no-message no-patch no-pathspec-file-nul no-pathspec-from-file no-quiet no-staged only-untracked patch '
        'pathspec-file-nul pathspec-from-file quiet staged',
        'message pathspec-from-file',
    ),
    'git tag': (
        'annotate cleanup color column contains create-reflog delete edit file force format ignore-case list '
        'local-user merged message no-annotate no-cleanup no-color no-column no-contains no-create-reflog no-edit '
        'no-file no-force no-format no-ignore-case no-local-user no-merged no-omit-empty no-points-at no-sign '
        'no-sort omit-empty points-at sign sort trailer verify',
        'cleanup contains file format local-user merged message no-contains no-merged points-at sort trailer',
    ),
    'git worktree': (
        'checkout detach dry-run expire force guess-remote lock no-checkout no-detach no-dry-run no-expire '
        'no-force no-guess-remote no-lock no-orphan no-porcelain no-quiet no-reason no-track no-verbose orphan '
        'porcelain quiet reason track verbose',
        'expire reason',
    ),
    'grep': (
        'after-context basic-regexp before-context binary binary-files byte-offset color colour context count '
        'dereference-recursive devices directories exclude exclude-dir exclude-from extended-regexp file '
        'files-with-matches files-without-match fixed-strings group-separator help ignore-case include '
        'initial-tab invert-match label line-buffered line-number line-regexp max-count no-filename '
        'no-group-separator no-ignore-case no-messages null null-data only-matching perl-regexp quiet recursive '
        'regexp silent text version with-filename word-regexp',
        'after-context before-context binary-files context devices directories exclude exclude-dir exclude-from '
        'file group-separator include label max-count regexp',
    ),
    'gzip': (
        'best decompress fast force help keep license list name no-name quiet recursive rsyncable stdout suffix '
        'synchronous test verbose version',
        'suffix',
    ),
    'install': (
        'backup compare context debug directory group help mode no-target-directory owner preserve-context '
        'preserve-timestamps strip strip-program suffix target-directory verbose version',
        'group mode owner strip-program suffix target-directory',
    ),
    'link': (
        'help version',
        '',
    ),
    'ln': (
        'backup directory force help interactive logical no-dereference no-target-directory physical relative '
        'suffix symbolic target-directory verbose version',
        'suffix target-directory',
    ),
    'mkdir': (
        'context help mode parents verbose version',
        'mode',
    ),
    'mkfifo': (
        'context help mode version',
        'mode',
    ),
    'mknod': (
        'context help mode version',
        'mode',
    ),
    'mktemp': (
        'directory dry-run help quiet suffix tmpdir version',
        'suffix',
    ),
    'mv': (
        'backup context debug exchange force help interactive no-clobber no-copy no-target-directory '
        'strip-trailing-slashes suffix target-directory update verbose version',
        'suffix target-directory',
    ),
    'rm': (
        'dir force help interactive no-preserve-root one-file-system preserve-root recursive verbose version',
        '',
    ),
    'rmdir': (
        'help ignore-fail-on-non-empty parents verbose version',
        '',
    ),
    'rsync': (
        '8-bit-output acls address append append-verify archive atimes backup backup-dir block-size blocking-io '
        'bwlimit cc checksum checksum-choice checksum-seed chmod chown compare-dest compress compress-choice '
        'compress-level config contimeout copy-as copy-dest copy-devices copy-dirlinks copy-links '
        'copy-unsafe-links crtimes cvs-exclude daemon debug del delay-updates delete delete-after delete-before '
        'delete-delay delete-during delete-excluded delete-missing-args devices dirs dparam dry-run early-input '
        'exclude exclude-from executability existing fake-super files-from filter force from0 fsync fuzzy group '
        'groupmap hard-links help human-readable i-r iconv ignore-errors ignore-existing ignore-missing-args '
        'ignore-times inc-recursive include include-from info inplace ipv4 ipv6 itemize-changes keep-dirlinks '
        'link-dest links list-only log-file log-file-format log-format max-alloc max-delete max-size min-size '
        'mkpath modify-window munge-links no-detach no-implied-dirs no-motd numeric-ids old-args old-dirs '
        'omit-dir-times omit-link-times one-file-system only-write-batch open-noatime out-format outbuf owner '
        'partial partial-dir password-file perms port preallocate progress protect-args protocol prune-empty-dirs '
        'quiet read-batch recursive relative remote-option remove-source-files rsh rsync-path safe-links '
        'secluded-args size-only skip-compress sockopts sparse specials stats stderr stop-after stop-at suffix '
        'super temp-dir timeout times trust-sender update usermap verbose version whole-file write-batch '
        'write-devices xattrs zc zl',
        'address backup-dir block-size bwlimit cc checksum-choice checksum-seed chmod chown compare-dest '
        'compress-choice compress-level config contimeout copy-as copy-dest debug dparam early-input exclude '
        'exclude-from files-from filter groupmap iconv include include-from info link-dest log-file '
        'log-file-format log-format max-alloc max-delete max-size min-size modify-window only-write-batch '
        'out-format outbuf partial-dir password-file port protocol read-batch remote-option rsh rsync-path '
        'skip-compress sockopts stderr stop-after stop-at suffix temp-dir timeout usermap write-batch zc zl',
    ),
    'sed': (
        'debug expression file follow-symlinks help in-place line-length null-data posix quiet regexp-extended '
        'sandbox separate silent unbuffered version',
        'expression file line-length',
    ),
    'shred': (
        'exact force help iterations random-source remove size verbose version zero',
        'iterations random-source size',
    ),
    'sort': (
        'batch-size buffer-size check compress-program debug dictionary-order field-separator files0-from '
        'general-numeric-sort help human-numeric-sort ignore-case ignore-leading-blanks ignore-nonprinting key '
        'merge month-sort numeric-sort output parallel random-sort random-source reverse sort stable '
        'temporary-directory unique version version-sort zero-terminated',
        'batch-size buffer-size compress-program field-separator files0-from key output parallel random-source '
        'sort temporary-directory',
    ),
    'split': (
        'additional-suffix bytes elide-empty-files filter help hex-suffixes line-bytes lines number '
        'numeric-suffixes separator suffix-length unbuffered verbose version',
        'additional-suffix bytes filter line-bytes lines number separator suffix-length',
    ),
    'tar': (
        'absolute-names acls add-file after-date anchored append atime-preserve auto-compress backup block-number '
        'blocking-factor bzip2 catenate check-device check-links checkpoint checkpoint-action clamp-mtime compare '
        'compress concatenate confirmation create delay-directory-restore delete dereference diff directory '
        'exclude exclude-backups exclude-caches exclude-caches-all exclude-caches-under exclude-from '
        'exclude-ignore exclude-ignore-recursive exclude-tag exclude-tag-all exclude-tag-under exclude-vcs '
        'exclude-vcs-ignores extract file files-from force-local format full-time get group group-map gunzip gzip '
        'hard-dereference help hole-detection ignore-case ignore-command-error ignore-failed-read ignore-zeros '
        'incremental index-file info-script interactive keep-directory-symlink keep-newer-files keep-old-files '
        'label level list listed-incremental lzip lzma lzop mode mtime multi-volume new-volume-script newer '
        'newer-mtime no-acls no-anchored no-auto-compress no-check-device no-delay-directory-restore '
        'no-ignore-case no-ignore-command-error no-null no-overwrite-dir no-quote-chars no-recursion '
        'no-same-owner no-same-permissions no-seek no-selinux no-unquote no-verbatim-files-from no-wildcards '
        'no-wildcards-match-slash no-xattrs null numeric-owner occurrence old-archive one-file-system '
        'one-top-level overwrite overwrite-dir owner owner-map pax-option portability posix preserve-order '
        'preserve-permissions quote-chars quoting-style read-full-records record-size recursion recursive-unlink '
        'remove-files restrict rmt-command rsh-command same-order same-owner same-permissions seek selinux '
        'show-defaults show-omitted-dirs show-snapshot-field-ranges show-stored-names show-transformed-names '
        'skip-old-files sort sparse sparse-version starting-file strip-components suffix tape-length test-label '
        'to-command to-stdout totals touch transform uncompress ungzip unlink-first unquote update usage '
        'use-compress-program utc verbatim-files-from verbose verify version volno-file warning wildcards '
        'wildcards-match-slash xattrs xattrs-exclude xattrs-include xform xz zstd',
        'add-file after-date blocking-factor checkpoint-action directory exclude exclude-from exclude-ignore '
        'exclude-ignore-recursive exclude-tag exclude-tag-all exclude-tag-under file files-from format group '
        'group-map hole-detection index-file info-script label level listed-incremental mode mtime '
        'new-volume-script newer newer-mtime no-quote-chars owner owner-map pax-option quote-chars quoting-style '
        'record-size rmt-command rsh-command sort sparse-version starting-file strip-components suffix '
        'tape-length to-command transform use-compress-program volno-file warning xattrs-exclude xattrs-include '
        'xform',
    ),
    'tee': (
        'append help ignore-interrupts output-error version',
        '',
    ),
    'touch': (
        'date help no-create no-dereference reference time version',
        'date reference time',
    ),
    'truncate': (
        'help io-blocks no-create reference size version',
        'reference size',
    ),
    'uniq': (
        'all-repeated check-chars count group help ignore-case repeated skip-chars skip-fields unique version '
        'zero-terminated',
        'check-chars skip-chars skip-fields',
    ),
    'unlink': (
        'help version',
        '',
    ),
    'wget': (
        'accept accept-regex adjust-extension append-output ask-password auth-no-challenge background '
        'backup-converted backups base bind-address body-data body-file ca-certificate ca-directory certificate '
        'certificate-type ciphers compression config connect-timeout content-disposition content-on-error '
        'continue convert-file-only convert-links crl-file cut-dirs debug default-page delete-after '
        'directory-prefix dns-timeout domains exclude-directories exclude-domains execute follow-ftp follow-tags '
        'force-directories force-html ftp-password ftp-user ftps-clear-data-connection ftps-fallback-to-ftp '
        'ftps-implicit ftps-resume-ssl header help hsts-file http-password http-user https-only ignore-case '
        'ignore-length ignore-tags include-directories inet4-only inet6-only input-file keep-session-cookies '
        'level limit-rate load-cookies local-encoding max-redirect method mirror no-cache no-check-certificate '
        'no-clobber no-config no-cookies no-directories no-dns-cache no-glob no-host-directories no-hsts '
        'no-http-keep-alive no-if-modified-since no-iri no-netrc no-parent no-passive-ftp no-proxy '
        'no-remove-listing no-use-server-timestamps no-verbose no-warc-compression no-warc-digests '
        'no-warc-keep-log output-document output-file page-requisites password pinnedpubkey post-data post-file '
        'prefer-family preserve-permissions private-key private-key-type progress protocol-directories '
        'proxy-password proxy-user quiet quota random-wait read-timeout recursive referer regex-type reject '
        'reject-regex rejected-log relative remote-encoding report-speed restrict-file-names retr-symlinks '
        'retry-connrefused retry-on-host-error retry-on-http-error save-cookies save-headers secure-protocol '
        'server-response show-progress span-hosts spider start-pos strict-comments timeout timestamping tries '
        'trust-server-names unlink use-askpass user user-agent verbose version wait waitretry warc-cdx warc-dedup '
        'warc-file warc-header warc-max-size warc-tempdir xattr',
        'accept accept-regex append-output backups base bind-address body-data body-file ca-certificate '
        'ca-directory certificate certificate-type ciphers compression config connect-timeout crl-file cut-dirs '
        'default-page directory-prefix dns-timeout domains exclude-directories exclude-domains execute '
        'follow-tags ftp-password ftp-user header http-password http-user ignore-tags include-directories '
        'input-file level limit-rate load-cookies local-encoding method output-document output-file password '
        'pinnedpubkey post-data post-file prefer-family private-key private-key-type progress proxy-password '
        'proxy-user quota read-timeout referer regex-type reject reject-regex rejected-log remote-encoding '
        'report-speed restrict-file-names retry-on-http-error save-cookies secure-protocol start-pos timeout '
        'tries use-askpass user user-agent wait waitretry warc-dedup warc-file warc-header warc-max-size '
        'warc-tempdir',
    ),
    'xz': (
        'arm arm64 armthumb block-list block-size check compress decompress delta extreme files files0 filters '
        'filters-help filters1 filters9 flush-timeout force format help ia64 ignore-check info-memory keep list '
        'long-help lzma1 lzma2 memlimit memlimit-compress memlimit-decompress memlimit-mt-decompress no-adjust '
        'no-sparse no-sync no-warn powerpc quiet riscv robot single-stream sparc stdout suffix test threads '
        'verbose version x86',
        'block-list block-size check filters filters1 filters9 flush-timeout format memlimit memlimit-compress '
        'memlimit-decompress memlimit-mt-decompress suffix threads',
    ),
    'zip': (
        'DOS-names VMS-dot-versions VMS-portable VMS-versions absolute-path adjust-sfx archive-clear '
        'archive-comment archive-set ascii before-date binary compression-method copy-entries delete '
        'difference-archive display-bytes display-counts display-dots display-globaldots display-usize '
        'display-volume dot-size encrypt entry-comments exclude fifo filesync fix fixfix freshen from-crlf '
        'from-date grow help ignore-case include junk-paths junk-sfx latest-time license log-append log-info '
        'logfile-path longnames more-help move must-match names-stdin no-dir-entries no-extra no-image no-wild '
        'notes output-file password paths preserve-case quiet recurse-paths recurse-patterns regex show-command '
        'show-debug show-files show-just-unicode show-options show-unicode split-bell split-pause split-size '
        'split-verbose suffixes symlinks system-hidden temp-path test to-crlf unicode unzip-command update '
        'use-privileges verbose volume-label wild-stop-dirs',
        'before-date compression-method dot-size exclude from-date include logfile-path output-file password '
        'split-size suffixes temp-path unicode unzip-command',
    ),
}
_ALIAS = {'gunzip': 'gzip', 'unxz': 'xz', 'lzma': 'xz', 'unlzma': 'xz', 'gawk': 'awk', 'mawk': 'awk', 'nawk': 'awk'}

# orden (o «git <sub>») -> (todas sus --largas, las que llevan valor obligatorio)
LARGAS_DE: Dict[str, Tuple[Tuple[str, ...], FrozenSet[str]]] = {
    o: (tuple("--" + n for n in todas.split()), frozenset("--" + n for n in valor.split()))
    for o, (todas, valor) in _LARGAS.items()
}
LARGAS_DE.update({a: LARGAS_DE[o] for a, o in _ALIAS.items()})
